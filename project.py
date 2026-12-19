"""Beginner-friendly project commands. Run: python project.py --help."""
import argparse
import csv
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def run(*arguments, env=None):
    subprocess.run([sys.executable, *map(str, arguments)], cwd=ROOT, env=env, check=True)


def require_checkpoints(directory):
    missing = [name for name in ('cnn', 'transfer') if not (directory / f'{name}.pt').is_file()]
    if missing:
        print(f'Missing checkpoints: {", ".join(missing)}.', flush=True)
        print('Train both first: .\\.venv\\Scripts\\python.exe project.py train'
              + (' --demo' if 'smoke' in directory.parts else ''), flush=True)
        return False
    return True


def samples():
    manifest = ROOT / 'artifacts/manifests/eval.csv'
    if not manifest.is_file():
        run('-m', 'voice_detection.pipeline', 'prepare')
    output = ROOT / 'artifacts/examples'
    output.mkdir(parents=True, exist_ok=True)
    counts, selected = {0: 0, 1: 0}, []
    with manifest.open(newline='', encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            label = int(row['label'])
            if counts[label] == 2:
                continue
            truth = 'real' if label == 0 else 'fake'
            name = f'{truth}_{row["id"]}.flac'
            shutil.copyfile(row['path'], output / name)
            selected.append(dict(filename=name, expected_label=truth, attack=row['attack']))
            counts[label] += 1
            if all(count == 2 for count in counts.values()):
                break
    with (output / 'expected_labels.csv').open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=['filename', 'expected_label', 'attack'])
        writer.writeheader()
        writer.writerows(selected)
    print(f'Upload these example files from: {output}', flush=True)
    print('Their real/fake prefixes are official dataset labels, not model predictions.', flush=True)
    for row in selected:
        print(f'  {row["filename"]} -> {row["expected_label"]}', flush=True)
    print('Four examples are for learning the app; use full evaluation to measure performance.', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for name, help_text in [('demo', 'Start website using existing tiny test models'),
                            ('run', 'Start website using full-training checkpoints')]:
        serve = sub.add_parser(name, help=help_text)
        serve.add_argument('--port', type=int, default=8000)
    train = sub.add_parser('train', help='Prepare dataset and train CNN, then Wav2Vec2')
    train.add_argument('--demo', action='store_true', help='Only 16 examples, for software checks')
    train.add_argument('--epochs', type=int, default=None)
    train.add_argument('--batch-size', type=int, default=8)
    evaluate = sub.add_parser('evaluate', help='Export model metrics and confusion matrices')
    evaluate.add_argument('--demo', action='store_true')
    sub.add_parser('samples', help='Copy two real and two fake evaluation examples for uploads')
    sub.add_parser('check', help='Run Django checks and tests')
    args = parser.parse_args()
    demo = args.command == 'demo' or getattr(args, 'demo', False)
    base = ROOT / 'artifacts' / ('smoke' if demo else '')
    directory = base / 'checkpoints'
    try:
        if args.command in ('demo', 'run'):
            if not require_checkpoints(directory):
                return 2
            env = os.environ.copy()
            # Explicitly override old terminal settings: run never uses demo models.
            env['VOICE_CHECKPOINT_DIR'] = str(directory)
            print(f'Using {"DEMO ONLY" if demo else "full-training"} checkpoint directory: {directory}', flush=True)
            print(f'Open http://127.0.0.1:{args.port}/ and keep this terminal open. Ctrl+C stops it.', flush=True)
            run('manage.py', 'runserver', f'127.0.0.1:{args.port}', '--noreload', env=env)
        elif args.command == 'train':
            print('Demo workflow only.' if demo else 'Full training can take hours on CPU. Keep this terminal open.', flush=True)
            run('-m', 'voice_detection.pipeline', 'prepare')
            epochs = args.epochs if args.epochs is not None else (1 if demo else 20)
            for name in ('cnn', 'transfer'):
                arguments = ['-m', 'voice_detection.pipeline', 'train', '--model', name,
                             '--epochs', epochs, '--batch-size', args.batch_size, '--output', directory]
                if demo:
                    arguments += ['--limit', 16]
                run(*arguments)
            print('Training complete. Next: project.py evaluate' + (' --demo' if demo else ''), flush=True)
        elif args.command == 'evaluate':
            if not require_checkpoints(directory):
                return 2
            arguments = ['-m', 'voice_detection.pipeline', 'evaluate', '--checkpoints',
                         directory / 'cnn.pt', directory / 'transfer.pt', '--output', base / 'reports']
            if demo:
                arguments += ['--limit', 16]
            run(*arguments)
            print(f'Results: {base / "reports" / "comparison.csv"}', flush=True)
        elif args.command == 'samples':
            samples()
        else:
            run('manage.py', 'check')
            run('manage.py', 'test', 'detector')
    except KeyboardInterrupt:
        print('\nStopped.', flush=True)
    except subprocess.CalledProcessError as exc:
        print(f'Command stopped (exit code {exc.returncode}). Read the error above.', flush=True)
        return exc.returncode
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
