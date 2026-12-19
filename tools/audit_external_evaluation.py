"""Validate downloaded external data and compare model-input hashes with XMAD."""
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import soundfile as sf
import torch
from voice_detection.audio import load_audio
from voice_detection.window_research import edge_audio

BASE = Path('artifacts/external_itw_20261210')
RAW = Path('dataset/external/itw_modulate_1000')
protocol = json.loads((BASE/'locked_protocol.json').read_text())
if hashlib.sha256((BASE/'manifest.csv').read_bytes()).hexdigest() != protocol['source_manifest_sha256']:
    raise ValueError('Upstream source manifest changed after the protocol lock.')
torch.set_num_threads(4)
xmad = defaultdict(list)
with Path('artifacts/xmad_en/manifests/audio_audit.jsonl').open(encoding='utf-8') as f:
    for line in f:
        row = json.loads(line)
        if row['processed_sha256']: xmad[row['processed_sha256']].append(row['id'])
with (BASE/'manifest.csv').open(newline='',encoding='utf-8-sig') as f:
    source = list(csv.DictReader(f))
rows, issues, all_audit = [], [], []
seen = defaultdict(list)
for row in source:
    path = RAW/'audio'/row['file']
    try:
        if row['label'] not in {'bonafide','spoof'}: raise ValueError('Unknown source label.')
        info = sf.info(path)
        center = load_audio(path, 4)
        inputs = [center,edge_audio(path,4),edge_audio(path,4,True)]
        hashes = [hashlib.sha256(x.numpy().tobytes()).hexdigest() for x in inputs]
        matches = sorted({identity for key in hashes for identity in xmad.get(key,[])})
        record = dict(id=row['file'],source_file=row['source_file'],speaker=row['speaker'],
            duration=info.duration,sample_rate=info.samplerate,channels=info.channels,
            file_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            center_sha256=hashes[0],start_sha256=hashes[1],end_sha256=hashes[2],xmad_exact_input_matches=matches)
        all_audit.append(record)
        if matches:
            issues.append(dict(id=row['file'],error='Exact model-input overlap with XMAD',matches=matches)); continue
        seen[hashes[0]].append(row['file'])
        rows.append(dict(id=row['file'],path=str(path.resolve()),label=int(row['label']=='spoof'),
            speaker=row['speaker'],pair_id='unpaired_'+row['source_file'],duration=info.duration,
            source_file=row['source_file']))
    except (ValueError,RuntimeError,OSError) as error:
        issues.append(dict(id=row['file'],error=f'{type(error).__name__}: {error}'))
if not rows: raise ValueError('No valid external audio.')
with (BASE/'evaluation.csv').open('w',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
with (BASE/'audio_audit.jsonl').open('w',encoding='utf-8') as f:
    for row in all_audit:f.write(json.dumps(row)+'\n')
summary = dict(completed_utc=datetime.now(timezone.utc).isoformat(),source_recordings=len(source),
    eligible_recordings=len(rows),labels=dict(Counter(r['label'] for r in rows)),
    speakers=len({r['speaker'] for r in rows}),excluded=issues,
    within_external_identical_center_groups=[v for v in seen.values() if len(v)>1],
    xmad_reference_input_hashes=len(xmad),exact_input_comparison='All three external crop hashes against every cached XMAD centre-input hash',
    input_identity_limits=protocol['overlap_limits'],
    input_manifest_sha256=hashlib.sha256((BASE/'evaluation.csv').read_bytes()).hexdigest(),
    raw_pcm_formats=dict(Counter(f"{r['sample_rate']}Hz/{r['channels']}ch" for r in all_audit)))
(BASE/'audit_summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False),encoding='utf-8')
print(json.dumps(summary,indent=2))
