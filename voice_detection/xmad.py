"""Prepare the official XMAD English archive for the existing training pipeline."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import stat
import time
import zipfile
import zlib

import numpy as np
import soundfile as sf
from sklearn.model_selection import GroupShuffleSplit

from .audio import load_audio

FIELDS = ['path', 'id', 'speaker', 'attack', 'label', 'source', 'official_split', 'pair_id']
SOURCE_NAMES = ('commonvoice-en', 'mailabs-en')


def now():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, indent=2), encoding='utf-8')
    temporary.replace(path)


def extract_archive(archive, root, update):
    """Check paths and ZIP CRCs; never overwrite an unrelated existing file."""
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zipped:
        infos = zipped.infolist()
        destinations = set()
        for info in infos:
            relative = PurePosixPath(info.filename)
            if relative.is_absolute() or '..' in relative.parts or '\\' in info.filename:
                raise ValueError(f'Unsafe ZIP path: {info.filename}')
            if not relative.parts or relative.parts[0] != 'en':
                raise ValueError(f'Unexpected archive member: {info.filename}')
            if stat.S_ISLNK(info.external_attr >> 16):
                raise ValueError(f'ZIP symlink is not allowed: {info.filename}')
            target = (root / info.filename).resolve()
            if not target.is_relative_to(root) or any(':' in part for part in relative.parts):
                raise ValueError(f'Extraction would leave dataset root: {info.filename}')
            normalized = str(target).casefold()
            if normalized in destinations:
                raise ValueError(f'Duplicate Windows ZIP path: {info.filename}')
            destinations.add(normalized)
        needed = sum(info.file_size for info in infos if not info.is_dir()
                     and not (root / info.filename).exists())
        if shutil.disk_usage(root).free < needed + 5 * 2**30:
            raise RuntimeError('Not enough space for extraction plus a 5 GiB reserve.')
        total = sum(not info.is_dir() for info in infos)
        complete = 0
        update(stage='extracting', files_total=total, files_completed=0,
               uncompressed_bytes=sum(info.file_size for info in infos))
        for info in infos:
            target = root / info.filename
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                if target.stat().st_size != info.file_size:
                    raise RuntimeError(f'Existing file has the wrong size: {target}')
                checksum = 0
                with target.open('rb') as handle:
                    for chunk in iter(lambda: handle.read(1024 * 1024), b''):
                        checksum = zlib.crc32(chunk, checksum)
                if checksum != info.CRC:
                    raise RuntimeError(f'Existing file failed ZIP CRC: {target}')
            else:
                partial = target.with_name(target.name + '.extracting')
                with zipped.open(info) as source, partial.open('wb') as output:
                    shutil.copyfileobj(source, output, length=1024 * 1024)
                # ZipExtFile validates CRC when fully read; size is checked too.
                if partial.stat().st_size != info.file_size:
                    raise RuntimeError(f'Incomplete extracted file: {info.filename}')
                partial.replace(target)
            complete += 1
            if complete % 2000 == 0 or complete == total:
                update(files_completed=complete)
                print(f'Extracted and CRC checked: {complete}/{total}', flush=True)


def read_metadata(root):
    records = []
    for source in SOURCE_NAMES:
        folder = root / 'en' / source
        with (folder / 'meta.csv').open(newline='', encoding='utf-8-sig') as handle:
            reader = csv.DictReader(handle)
            required = {'sample_name', 'is_fake', 'speaker_id', 'meta'}
            if source == 'commonvoice-en':
                required.add('split')
            if not required.issubset(reader.fieldnames or []):
                raise ValueError(f'Missing metadata columns for {source}.')
            for row in reader:
                if row['is_fake'] not in ('0', '1'):
                    raise ValueError(f'Invalid binary label: {row}')
                label = int(row['is_fake'])
                name = row['sample_name']
                if not name or Path(name).name != name or '/' in name or '\\' in name:
                    raise ValueError(f'Invalid recording name: {name}')
                if not row['speaker_id'].strip():
                    raise ValueError(f'Missing speaker: {name}')
                if (row['meta'] == 'real') != (label == 0):
                    raise ValueError(f'Label/generator mismatch: {name}')
                if source == 'commonvoice-en':
                    if row['split'] not in ('train', 'val'):
                        raise ValueError(f'Unknown official split: {row["split"]}')
                    official = 'train' if row['split'] == 'train' else 'test_id'
                else:
                    official = 'test_ood'
                category = 'fake' if label else 'real'
                path = (folder / category / name).resolve()
                if not path.is_file():
                    raise FileNotFoundError(path)
                records.append(dict(path=str(path), id=f'en/{source}/{category}/{name}',
                    speaker=row['speaker_id'], attack=row['meta'], label=label,
                    source=source, official_split=official, pair_id=f'en/{source}/{name}'))
    ids = [row['id'] for row in records]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate metadata recording IDs.')
    referenced = {Path(row['path']) for row in records}
    actual = {path.resolve() for path in (root / 'en').rglob('*.wav')}
    if referenced != actual:
        raise ValueError(f'Audio/metadata coverage mismatch: {len(actual-referenced)} unlisted files.')
    return records


def split_records(records, fraction=0.1, seed=42):
    """The released commonvoice 'val' is the official in-domain TEST, not our dev."""
    official_train = [row for row in records if row['official_split'] == 'train']
    splitter = GroupShuffleSplit(n_splits=1, test_size=fraction, random_state=seed)
    train_index, dev_index = next(splitter.split(official_train,
        groups=[row['speaker'] for row in official_train]))
    splits = dict(train=[official_train[i] for i in train_index],
                  dev=[official_train[i] for i in dev_index],
                  test_id=[r for r in records if r['official_split'] == 'test_id'],
                  test_ood=[r for r in records if r['official_split'] == 'test_ood'])
    for name, rows in splits.items():
        if set(row['label'] for row in rows) != {0, 1}:
            raise ValueError(f'{name} must contain both labels.')
    for index, left in enumerate(splits):
        for right in list(splits)[index+1:]:
            for key in ('speaker', 'id', 'path', 'pair_id'):
                common = {r[key] for r in splits[left]} & {r[key] for r in splits[right]}
                if common:
                    raise ValueError(f'{key} overlap between {left} and {right}: {len(common)}')
    return splits


def inspect_audio(row):
    try:
        info = sf.info(row['path'])
        waveform = load_audio(row['path'], seconds=4.0)
        data = waveform.numpy()
        if data.shape != (64000,) or not np.isfinite(data).all():
            raise ValueError('Invalid preprocessed audio.')
        return dict(id=row['id'], sample_rate=info.samplerate, channels=info.channels,
                    duration=info.duration, processed_sha256=hashlib.sha256(data.tobytes()).hexdigest(),
                    error='')
    except Exception as error:
        return dict(id=row['id'], sample_rate=None, channels=None, duration=None,
                    processed_sha256=None, error=f'{type(error).__name__}: {error}')


def write_csv(path, rows, fields):
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def prepare(args):
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    state = dict(status='running', started_utc=now(), archive=str(args.archive.resolve()),
                 root=str(args.root.resolve()), seed=args.seed, validation_speaker_fraction=args.validation_fraction)

    def update(**values):
        state.update(values, updated_utc=now())
        write_json(output / 'preparation_status.json', state)

    try:
        extract_archive(args.archive, args.root, update)
        update(stage='reading_metadata')
        records = read_metadata(args.root.resolve())
        splits = split_records(records, args.validation_fraction, args.seed)
        membership = {r['id']: name for name, rows in splits.items() for r in rows}
        update(stage='validating_audio', audio_total=len(records), audio_completed=0)
        hashes = defaultdict(lambda: defaultdict(list))
        issues = []
        durations = []
        rates, channels = Counter(), Counter()
        with (output / 'audio_audit.jsonl').open('w', encoding='utf-8') as handle:
            with ThreadPoolExecutor(max_workers=args.workers) as pool:
                for index, result in enumerate(pool.map(inspect_audio, records), 1):
                    handle.write(json.dumps(result) + '\n')
                    if result['error']:
                        issues.append(result)
                    else:
                        hashes[result['processed_sha256']][membership[result['id']]].append(result['id'])
                        rates[result['sample_rate']] += 1
                        channels[result['channels']] += 1
                        durations.append(result['duration'])
                    if index % 1000 == 0 or index == len(records):
                        update(audio_completed=index, invalid_audio=len(issues))
                        print(f'Audio preprocessing checked: {index}/{len(records)}; invalid={len(issues)}', flush=True)
        overlap = [dict(processed_sha256=key, splits=dict(value))
                   for key, value in hashes.items() if len(value) > 1]
        write_json(output / 'cross_split_audio_duplicates.json', overlap)
        write_json(output / 'audio_issues.json', issues)
        summary = dict(dataset='XMAD-Bench English', language='en', ready=False,
            total_recordings=len(records), seed=args.seed, validation_speaker_fraction=args.validation_fraction,
            split_policy='Official CommonVoice train split divided by speaker into train/dev. '
                         'Official CommonVoice val retained as test_id. All M-AILABS retained as test_ood. '
                         'eval.csv is an explicit compatibility alias of test_ood.csv.',
            splits={name: dict(recordings=len(rows), real=sum(r['label']==0 for r in rows),
                        fake=sum(r['label']==1 for r in rows), speakers=len({r['speaker'] for r in rows}),
                        generators=dict(Counter(r['attack'] for r in rows))) for name, rows in splits.items()},
            invalid_audio=len(issues), cross_split_processed_audio_duplicates=len(overlap),
            audio_sample_rates=dict(rates), audio_channels=dict(channels),
            duration_seconds=dict(min=min(durations), max=max(durations), total=sum(durations)),
            archive=str(args.archive.resolve()), archive_size_bytes=args.archive.stat().st_size,
            source_revision='b74829ad779592e033ebc73be23c7959bf808aae',
            extraction_crc_checked=True, all_model_input_windows_checked=True,
            original_source='https://huggingface.co/datasets/unibuc-cs/XMAD-Bench',
            reference='https://aclanthology.org/2026.findings-eacl.162/')
        write_json(output / 'summary.json', summary)
        if issues or overlap:
            raise RuntimeError(f'Preparation audit needs attention: {len(issues)} invalid recordings, '
                               f'{len(overlap)} cross-split identical model inputs. See audit JSON files.')
        for name, rows in splits.items():
            write_csv(output / f'{name}.csv', rows, FIELDS)
        shutil.copyfile(output / 'test_ood.csv', output / 'eval.csv')
        summary['ready'] = True
        summary['completed_utc'] = now()
        write_json(output / 'summary.json', summary)
        update(status='complete', stage='ready', elapsed_seconds=round(time.monotonic()-started, 1),
               manifests=str(output))
        print(json.dumps(summary, indent=2), flush=True)
    except BaseException as error:
        update(status='failed', error=f'{type(error).__name__}: {error}')
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, default=Path('C:/Users/Admin2/Downloads/XMAD-Bench/en.zip'))
    parser.add_argument('--root', type=Path, default=Path('dataset/raw/XMAD-Bench'))
    parser.add_argument('--output', type=Path, default=Path('artifacts/xmad_en/manifests'))
    parser.add_argument('--validation-fraction', type=float, default=0.1)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--workers', type=int, default=8)
    args = parser.parse_args()
    if not 0 < args.validation_fraction < 1 or args.workers < 1:
        parser.error('Use a validation fraction between 0 and 1 and workers >= 1.')
    prepare(args)


if __name__ == '__main__':
    main()
