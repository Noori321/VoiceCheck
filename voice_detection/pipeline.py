"""Run with: python -m voice_detection.pipeline --help."""
import argparse
import csv
import json
import os
import random
import time
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix, classification_report, roc_auc_score
from torch.utils.data import DataLoader, TensorDataset
from tqdm import tqdm

from .audio import load_audio
from .data import AudioDataset, prepare, read_rows
from .models import build_model


def synchronize(device):
    if device.type == 'cuda':
        torch.cuda.synchronize()


def load_checkpoint(path, device='cpu'):
    checkpoint = torch.load(path, map_location='cpu', weights_only=True)
    model = build_model(checkpoint['model'])
    model.load_state_dict(checkpoint['state_dict'])
    return model.to(device).eval(), checkpoint


def train(args):
    torch.manual_seed(args.seed)
    random.seed(args.seed)
    np.random.seed(args.seed)
    device = torch.device(args.device)
    rows = {s: read_rows(Path(args.manifests) / f'{s}.csv', args.limit, args.seed)
            for s in ('train', 'dev')}
    print(f'Model: {args.model} | Train: {len(rows["train"])} | Dev: {len(rows["dev"])} | Device: {device}', flush=True)
    if set(r['speaker'] for r in rows['train']) & set(r['speaker'] for r in rows['dev']):
        raise ValueError('Training/development speaker overlap.')
    model = build_model(args.model, pretrained=args.model == 'transfer').to(device)
    datasets = {s: AudioDataset(rows[s], args.seconds) for s in rows}
    if args.model == 'transfer':
        # Extract each split once; only the classification head is optimized.
        for split in datasets:
            embeddings, labels = [], []
            for x, y in tqdm(DataLoader(datasets[split], batch_size=args.batch_size), desc=f'Embed {split}'):
                embeddings.append(model.embed(x.to(device)).cpu())
                labels.append(y)
            datasets[split] = TensorDataset(torch.cat(embeddings), torch.cat(labels))
    loaders = {s: DataLoader(datasets[s], batch_size=args.batch_size, shuffle=s == 'train',
                             num_workers=0) for s in datasets}
    counts = np.bincount([r['label'] for r in rows['train']], minlength=2)
    if (counts == 0).any():
        raise ValueError('Training needs both real and fake samples.')
    weights = torch.tensor(counts.sum() / (2 * counts), dtype=torch.float32, device=device)
    loss_fn = torch.nn.CrossEntropyLoss(weight=weights)
    optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=args.lr)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    history, best, stale = [], -1.0, 0
    for epoch in range(1, args.epochs + 1):
        model.train()
        train_loss = 0.0
        for x, y in tqdm(loaders['train'], desc=f'Epoch {epoch}/{args.epochs}'):
            x, y = x.to(device), y.to(device)
            optimizer.zero_grad()
            logits = model.head(x) if args.model == 'transfer' else model(x)
            loss = loss_fn(logits, y)
            loss.backward()
            optimizer.step()
            train_loss += loss.item() * len(y)
        model.eval()
        truth, predictions = [], []
        with torch.inference_mode():
            for x, y in tqdm(loaders['dev'], desc='Validate'):
                x = x.to(device)
                logits = model.head(x) if args.model == 'transfer' else model(x)
                truth.extend(y.tolist())
                predictions.extend(logits.argmax(1).cpu().tolist())
        f1 = precision_recall_fscore_support(truth, predictions, average='macro', zero_division=0)[2]
        record = dict(epoch=epoch, train_loss=train_loss / len(datasets['train']), dev_macro_f1=float(f1))
        history.append(record)
        print(record, flush=True)
        if f1 > best:
            best, stale = f1, 0
            torch.save(dict(model=args.model, state_dict=model.cpu().state_dict(), seconds=args.seconds,
                            seed=args.seed, limit=args.limit, labels=['real', 'fake'], epoch=epoch,
                            training_samples=len(rows['train']), development_samples=len(rows['dev']),
                            dev_macro_f1=float(f1), pretrained='WAV2VEC2_BASE' if args.model == 'transfer' else None),
                       output / f'{args.model}.pt')
            model.to(device)
        else:
            stale += 1
        (output / f'{args.model}_history.json').write_text(json.dumps(history, indent=2))
        if stale >= args.patience:
            break


def evaluate(args):
    os.environ.setdefault('MPLCONFIGDIR', str(Path('.cache/matplotlib').resolve()))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from sklearn.metrics import ConfusionMatrixDisplay

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    rows = read_rows(args.manifest, args.limit, args.seed)
    comparisons, seconds = [], set()
    for checkpoint_path in args.checkpoints:
        device = torch.device(args.device)
        model, checkpoint = load_checkpoint(checkpoint_path, device)
        seconds.add(checkpoint['seconds'])
        if len(seconds) > 1:
            raise ValueError('Compare checkpoints trained with the same audio duration.')
        # Warm-up excluded; measured batch=1 latency includes disk decode and preprocessing.
        with torch.inference_mode():
            warm = load_audio(rows[0]['path'], checkpoint['seconds']).unsqueeze(0).to(device)
            for _ in range(3):
                model(warm)
            synchronize(device)
            truth, predictions, latencies, records = [], [], [], []
            for row in tqdm(rows, desc=f'Evaluate {checkpoint["model"]}'):
                synchronize(device)
                start = time.perf_counter()
                waveform = load_audio(row['path'], checkpoint['seconds']).unsqueeze(0).to(device)
                probability = model(waveform).softmax(1)[0, 1].item()
                synchronize(device)
                elapsed = (time.perf_counter() - start) * 1000
                prediction = int(probability >= 0.5)
                truth.append(row['label'])
                predictions.append(prediction)
                latencies.append(elapsed)
                records.append(dict(id=row['id'], attack=row['attack'], label=row['label'],
                                    prediction=prediction, fake_probability=probability, inference_ms=elapsed))
        precision, recall, f1, _ = precision_recall_fscore_support(
            truth, predictions, average='binary', pos_label=1, zero_division=0)
        macro = precision_recall_fscore_support(truth, predictions, average='macro', zero_division=0)[2]
        matrix = confusion_matrix(truth, predictions, labels=[0, 1])
        report = dict(model=checkpoint['model'], samples=len(rows), accuracy=accuracy_score(truth, predictions),
                      precision=float(precision), recall=float(recall), f1=float(f1), macro_f1=float(macro),
                      roc_auc=float(roc_auc_score(truth, [r['fake_probability'] for r in records]))
                          if len(set(truth)) == 2 else None,
                      mean_inference_ms=float(np.mean(latencies)), median_inference_ms=float(np.median(latencies)),
                      p95_inference_ms=float(np.percentile(latencies, 95)), device=str(device),
                      training_subset_limit=checkpoint['limit'], evaluation_subset_limit=args.limit,
                      seconds=checkpoint['seconds'], seed=args.seed, threshold=0.5,
                      torch_version=str(torch.__version__), threads=torch.get_num_threads(),
                      timing='Warm batch=1; disk decode, preprocessing, forward pass and CPU result; excludes model loading',
                      confusion_matrix=matrix.tolist(),
                      classification_report=classification_report(truth, predictions, labels=[0, 1],
                          target_names=['real', 'fake'], output_dict=True, zero_division=0))
        name = checkpoint['model']
        (output / f'{name}_metrics.json').write_text(json.dumps(report, indent=2))
        with (output / f'{name}_predictions.csv').open('w', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
        ConfusionMatrixDisplay(matrix, display_labels=['Real', 'Fake']).plot(cmap='Blues', values_format='d')
        plt.title(f'{name}: held-out evaluation (n={len(rows)})')
        plt.tight_layout()
        plt.savefig(output / f'{name}_confusion_matrix.png', dpi=160)
        plt.close()
        comparisons.append({k: report[k] for k in ('model', 'samples', 'accuracy', 'precision', 'recall', 'f1',
                                                 'macro_f1', 'roc_auc', 'mean_inference_ms', 'p95_inference_ms')})
        del model
    with (output / 'comparison.csv').open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(comparisons[0]))
        writer.writeheader()
        writer.writerows(comparisons)
    print(json.dumps(comparisons, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--threads', type=int, default=4)
    sub = parser.add_subparsers(dest='command', required=True)
    prep = sub.add_parser('prepare', help='Validate official protocols and create manifests')
    prep.add_argument('--root', default='dataset/raw/LA')
    prep.add_argument('--output', default='artifacts/manifests')
    fit = sub.add_parser('train')
    fit.add_argument('--model', choices=['cnn', 'transfer'], required=True)
    fit.add_argument('--manifests', default='artifacts/manifests')
    fit.add_argument('--output', default='artifacts/checkpoints')
    fit.add_argument('--epochs', type=int, default=20)
    fit.add_argument('--patience', type=int, default=5)
    fit.add_argument('--batch-size', type=int, default=8)
    fit.add_argument('--seconds', type=float, default=4.0)
    fit.add_argument('--lr', type=float, default=0.001)
    fit.add_argument('--limit', type=int, default=0, help='Balanced smoke subset; 0 = all data')
    fit.add_argument('--seed', type=int, default=42)
    fit.add_argument('--device', default='cuda' if torch.cuda.is_available() else 'cpu')
    ev = sub.add_parser('evaluate')
    ev.add_argument('--checkpoints', nargs='+', required=True)
    ev.add_argument('--manifest', default='artifacts/manifests/eval.csv')
    ev.add_argument('--output', default='artifacts/reports')
    ev.add_argument('--limit', type=int, default=0)
    ev.add_argument('--seed', type=int, default=42)
    ev.add_argument('--device', default='cuda' if torch.cuda.is_available() else 'cpu')
    args = parser.parse_args()
    torch.set_num_threads(args.threads)
    # Keep pretrained downloads inside the project.
    torch.hub.set_dir(str(Path('.cache/torch').resolve()))
    if args.command == 'prepare':
        prepare(args.root, args.output)
    elif args.command == 'train':
        if args.epochs < 1 or args.seconds < 0.5 or args.batch_size < 1 or args.limit < 0:
            parser.error('Use epochs>=1, seconds>=0.5, batch-size>=1 and limit>=0.')
        train(args)
    else:
        evaluate(args)


if __name__ == '__main__':
    main()
