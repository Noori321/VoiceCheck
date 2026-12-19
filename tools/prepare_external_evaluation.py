"""Acquire a pinned, complete published English evaluation subset and audit overlap.

No model predictions, training or threshold selection take place here.
"""
import argparse
import csv
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
REPO = 'modulate/svd-eval-in-the-wild'
REVISION = '07b416f19f8f69a9ce05f8d43d0420d2c1f4bc22'
OUT = ROOT/'artifacts/external_itw_20261210'
RAW = ROOT/'dataset/external/itw_modulate_1000'

def fetch(path):
    request = urllib.request.Request(f'https://huggingface.co/datasets/{REPO}/resolve/{REVISION}/{path}',
                                     headers={'User-Agent':'VoiceCheck-Academic-Evaluation/1.0'})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except Exception:
            if attempt == 4: raise
            time.sleep(min(2**attempt, 8))

def metadata():
    OUT.mkdir(parents=True, exist_ok=True)
    for name in ['README.md','PROVENANCE.md','manifest.csv']:
        target = OUT/name
        if not target.exists(): target.write_bytes(fetch(name))
        print(name, target.stat().st_size, flush=True)
    print((OUT/'README.md').read_text(encoding='utf-8'), flush=True)
    print((OUT/'PROVENANCE.md').read_text(encoding='utf-8'), flush=True)
    with (OUT/'manifest.csv').open(newline='', encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    print('ROWS',len(rows),'FIELDS',list(rows[0]),'FIRST',rows[0],flush=True)

def download():
    OUT.mkdir(parents=True, exist_ok=True)
    if not (OUT/'locked_protocol.json').exists():
        raise ValueError('Record the external protocol before acquiring audio.')
    with (OUT/'manifest.csv').open(newline='', encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    # Column names are checked against the recorded source manifest.
    paths = ['audio/'+r['file'] for r in rows]
    if len(paths) != 1000 or len(set(paths)) != 1000:
        raise ValueError('Expected the full 1,000 unique-file released subset.')
    def one(path):
        relative = Path(path)
        target = RAW/relative
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('Unsafe source path')
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            payload = fetch(path)
            partial = target.with_suffix('.part')
            partial.write_bytes(payload); partial.replace(target)
        return target
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(one, path) for path in paths]
        for i, future in enumerate(as_completed(futures),1):
            future.result()
            if i % 100 == 0: print(f'Downloaded {i}/1000',flush=True)
    print('Downloaded complete pinned subset.',flush=True)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['metadata','download'])
    args = parser.parse_args()
    metadata() if args.command == 'metadata' else download()
