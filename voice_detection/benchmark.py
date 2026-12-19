"""Short real-data CUDA benchmark; never writes model checkpoints or uses eval data."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import time

import torch
from torch.utils.data import DataLoader, TensorDataset

from .data import AudioDataset, read_rows
from .models import build_model


def timed_batches(loader, operation):
    torch.cuda.synchronize()
    started = time.perf_counter()
    count = 0
    for x, y in loader:
        operation(x.cuda(), y.cuda())
        count += len(y)
    torch.cuda.synchronize()
    return dict(samples=count, seconds=time.perf_counter() - started)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--samples', type=int, default=128)
    args = parser.parse_args()
    if not torch.cuda.is_available():
        parser.error('CUDA is required for this benchmark.')
    if args.samples < 16:
        parser.error('Use at least 16 samples.')
    torch.set_num_threads(4)
    torch.manual_seed(42)
    torch.hub.set_dir(str(Path('.cache/torch').resolve()))
    output = Path('artifacts/benchmarks') / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    output.mkdir(parents=True, exist_ok=False)
    rows = {s: read_rows(f'artifacts/manifests/{s}.csv', args.samples, 42) for s in ('train', 'dev')}
    sizes = {s: len(read_rows(f'artifacts/manifests/{s}.csv')) for s in ('train', 'dev', 'eval')}
    report = dict(gpu=torch.cuda.get_device_name(), torch=str(torch.__version__),
                  cuda=torch.version.cuda, sizes=sizes, samples=args.samples, threads=4,
                  note='Short warm-run extrapolation; not model quality or a guaranteed completion time.')
    loss_fn = torch.nn.CrossEntropyLoss()
    for name, batch in [('cnn', 8), ('transfer', 2)]:
        print(f'Benchmark {name}, batch={batch}', flush=True)
        model = build_model(name, pretrained=name == 'transfer').cuda()
        optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=.001)
        loaders = {s: DataLoader(AudioDataset(rows[s], 4), batch_size=batch) for s in rows}
        torch.cuda.reset_peak_memory_stats()
        if name == 'transfer':
            collected = {s: ([], []) for s in rows}
            def embed(x, y):
                with torch.inference_mode():
                    features = model.embed(x).cpu()
                collected[split][0].append(features)
                collected[split][1].append(y.cpu())
            # Warm up CUDA kernels before measuring.
            with torch.inference_mode():
                model(next(iter(loaders['train']))[0].cuda())
            timings = {}
            for split in rows:
                timings[split] = timed_batches(loaders[split], embed)
            embedding_seconds = sum(timings[s]['seconds'] / timings[s]['samples'] * sizes[s] for s in rows)
            loaders = {s: DataLoader(TensorDataset(torch.cat(collected[s][0]).clone(),
                        torch.cat(collected[s][1])), batch_size=batch) for s in rows}
        else:
            timings, embedding_seconds = {}, 0
        def train_step(x, y):
            optimizer.zero_grad(set_to_none=True)
            logits = model.head(x) if name == 'transfer' else model(x)
            loss_fn(logits, y).backward()
            optimizer.step()
        model.train()
        warm_x, warm_y = next(iter(loaders['train']))
        for _ in range(3):
            train_step(warm_x.cuda(), warm_y.cuda())
        training = timed_batches(loaders['train'], train_step)
        model.eval()
        def validate(x, y):
            with torch.inference_mode():
                logits = model.head(x) if name == 'transfer' else model(x)
                # Match pipeline validation's CPU synchronization.
                logits.argmax(1).cpu().tolist()
        validation = timed_batches(loaders['dev'], validate)
        epoch_seconds = sum(t['seconds'] / t['samples'] * sizes[s]
                            for s, t in [('train', training), ('dev', validation)])
        # Full evaluator uses batch=1, including decoding and preprocessing.
        def infer(x, y):
            with torch.inference_mode():
                model(x).softmax(1)[0, 1].item()
        inference = timed_batches(DataLoader(AudioDataset(rows['dev'], 4), batch_size=1), infer)
        entry = dict(batch_size=batch, training=training, validation=validation,
                     embedding=timings, estimated_embedding_seconds=embedding_seconds,
                     estimated_epoch_seconds=epoch_seconds,
                     estimated_20_epoch_training_seconds=embedding_seconds + 20 * epoch_seconds,
                     inference=inference,
                     estimated_evaluation_seconds=inference['seconds'] / inference['samples'] * sizes['eval'],
                     peak_allocated_vram_mb=torch.cuda.max_memory_allocated() / 2**20,
                     peak_reserved_vram_mb=torch.cuda.max_memory_reserved() / 2**20)
        report[name] = entry
        print(json.dumps(entry, indent=2), flush=True)
        (output / 'benchmark.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        del model, optimizer, loaders
        if name == 'transfer':
            del collected
        torch.cuda.empty_cache()
    print(f'Report: {output / "benchmark.json"}', flush=True)


if __name__ == '__main__':
    main()
