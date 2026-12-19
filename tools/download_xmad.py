"""Download the official XMAD-Bench repository, with resumable transfers and status files."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import time

import requests
from huggingface_hub import hf_hub_download

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault('HF_HOME', str(ROOT / '.cache' / 'huggingface'))
os.environ.setdefault('HF_HUB_DISABLE_IMPLICIT_TOKEN', '1')
os.environ.setdefault('HF_HUB_DOWNLOAD_TIMEOUT', '60')

REPO = 'unibuc-cs/XMAD-Bench'


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def inventory():
    response = requests.get(f'https://huggingface.co/api/datasets/{REPO}',
                            params={'blobs': 'true'}, timeout=60)
    response.raise_for_status()
    info = response.json()
    files = []
    for item in info['siblings']:
        name = item['rfilename']
        if Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('Unsafe file path in repository metadata.')
        lfs = item.get('lfs') or {}
        files.append(dict(path=name, size=item.get('size', lfs.get('size', 0)),
                          sha256=lfs.get('sha256')))
    return dict(repo=REPO, revision=info['sha'], files=files,
                expected_bytes=sum(item['size'] for item in files))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--destination', type=Path, required=True)
    parser.add_argument('--inspect', action='store_true')
    parser.add_argument('--files', nargs='+', help='Download only these repository files, e.g. en.zip')
    args = parser.parse_args()
    details = inventory()
    if args.files:
        available = {item['path'] for item in details['files']}
        missing = set(args.files) - available
        if missing:
            parser.error(f'Unknown repository files: {", ".join(sorted(missing))}')
        selected = set(args.files)
        details['files'] = [item for item in details['files'] if item['path'] in selected]
        details['expected_bytes'] = sum(item['size'] for item in details['files'])
        details['requested_files'] = args.files
    print(json.dumps(details, indent=2), flush=True)
    if args.inspect:
        return 0
    destination = args.destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    manifest = destination / 'download_manifest.json'
    manifest.write_text(json.dumps(details, indent=2), encoding='utf-8')
    status_path = destination / 'download_status.json'
    status = dict(repo=REPO, revision=details['revision'], destination=str(destination),
                  started_utc=utc_now(), status='running', expected_bytes=details['expected_bytes'],
                  completed_files=[], current_file=None, completed_bytes=0, requested_files=args.files)

    def save_status():
        status['updated_utc'] = utc_now()
        temporary = status_path.with_suffix('.tmp')
        temporary.write_text(json.dumps(status, indent=2), encoding='utf-8')
        temporary.replace(status_path)

    # Metadata first, then smaller archives, making useful progress visible early.
    files = sorted(details['files'], key=lambda item: (item['path'].endswith('.zip'), item['size']))
    needed = sum(max(0, item['size'] - ((destination / item['path']).stat().st_size
                 if (destination / item['path']).is_file() else 0)) for item in files)
    if shutil.disk_usage(destination).free < needed + 5 * 2**30:
        status.update(status='failed', error='Insufficient free space for archives plus a 5 GiB reserve.')
        save_status()
        raise RuntimeError(status['error'])
    save_status()
    try:
        for index, item in enumerate(files, 1):
            status.update(current_file=item['path'], file_index=index, total_files=len(files))
            save_status()
            print(f'[{index}/{len(files)}] Downloading {item["path"]} ({item["size"] / 1e9:.3f} GB)', flush=True)
            for attempt in range(1, 9):
                try:
                    path = Path(hf_hub_download(repo_id=REPO, repo_type='dataset',
                                filename=item['path'], revision=details['revision'], local_dir=destination,
                                token=False))
                    break
                except Exception as exc:
                    if attempt == 8:
                        raise
                    print(f'Download interrupted: {type(exc).__name__}. Retrying in 30 seconds ({attempt}/8).', flush=True)
                    status.update(last_retry_error=type(exc).__name__, retry_attempt=attempt)
                    save_status()
                    time.sleep(30)
            if path.stat().st_size != item['size']:
                raise RuntimeError(f'File size mismatch: {item["path"]}')
            if item['sha256']:
                print(f'Verifying SHA-256: {item["path"]}', flush=True)
                checksum = hashlib.sha256()
                with path.open('rb') as handle:
                    for block in iter(lambda: handle.read(8 * 1024 * 1024), b''):
                        checksum.update(block)
                if checksum.hexdigest() != item['sha256']:
                    raise RuntimeError(f'SHA-256 mismatch: {item["path"]}')
            final_path = destination / item['path']
            if path != final_path:
                path.replace(final_path)
            status['completed_files'].append(item['path'])
            status['completed_bytes'] += item['size']
            status.update(current_file_bytes=0, received_bytes=status['completed_bytes'])
            save_status()
            print(f'Completed and checked: {item["path"]}', flush=True)
        status.update(status='complete', current_file=None, finished_utc=utc_now())
        save_status()
        print(f'DOWNLOAD COMPLETE: {destination}', flush=True)
        return 0
    except BaseException as exc:
        status.update(status='interrupted' if isinstance(exc, KeyboardInterrupt) else 'failed',
                      error_type=type(exc).__name__, error=str(exc)[:1000])
        save_status()
        raise


if __name__ == '__main__':
    raise SystemExit(main())
