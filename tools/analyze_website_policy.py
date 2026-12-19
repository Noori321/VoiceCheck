"""Replay website review rules on saved GPU scores; no new model inference.

The shared website audio loader checks validation, silent crops and duplicates.
This is policy evaluation, not a CPU latency benchmark or independent test.
"""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np
import torch

from detector.service import summarize_windows
from voice_detection.audio import load_audio_windows
from voice_detection.window_research import summarize


def main(base):
    torch.set_num_threads(4)
    protocol = json.loads((base/'protocol.json').read_text())
    if protocol['status'] != 'complete':
        raise ValueError('Scoring run is not complete.')
    with Path(protocol['manifest']).open(newline='', encoding='utf-8') as f:
        paths = {r['id']: r['path'] for r in csv.DictReader(f)}
    with (base/'recordings.csv').open(newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    by_id = {}
    for row in rows:
        by_id.setdefault(row['id'], []).append(row)
    output = []
    rejected = []
    silent = 0
    for number, (identity, models) in enumerate(by_id.items(), start=1):
        try:
            path = Path(paths[identity])
            if path.suffix.lower() not in {'.wav', '.flac', '.ogg'}:
                raise ValueError('Unsupported website file extension.')
            if path.stat().st_size > 10 * 1024 * 1024:
                raise ValueError('Maximum website file size is 10 MB.')
            windows, waveforms, duration = load_audio_windows(path, 4, 60)
        except (ValueError, RuntimeError) as error:
            rejected.append(dict(id=identity, reason=str(error)))
            continue
        silent += any(w['issue'] for w in windows)
        for row in models:
            scores = [None] * len(waveforms)
            for window in windows:
                index = window['unique_index']
                if index is not None:
                    value = float(row[window['position']+'_score'])
                    if scores[index] is not None and abs(scores[index]-value) > 1e-6:
                        raise ValueError('Duplicate crop scores disagree.')
                    scores[index] = value
            result = summarize_windows(windows, scores, smoke_model=False)
            # Silent edge exclusion can change the mean; otherwise it must agree.
            if not any(w['issue'] for w in windows) and abs(result['probability']-float(row['mean_score'])) > 1e-6:
                raise ValueError('Website/research unique-window mean mismatch.')
            output.append(dict(model=row['model'], id=identity, label=int(row['label']),
                mean_score=result['probability'], needs_review=result['needs_review'],
                unique_views=len(waveforms), duration=duration,
                review_reasons=' | '.join(result['review_reasons'])))
        if number % 1000 == 0:
            print(f'Website policy: {number}/{len(by_id)} audio files checked', flush=True)
    report = dict(
        evaluation='Exploratory replay of actual website validation and review rules, with saved GPU model scores',
        original_recordings=len(by_id), validation_rejected=len(rejected),
        rejected_recordings=rejected, recordings_with_silent_crops=silent,
        score_provenance_sha256=hashlib.sha256((base/'recordings.csv').read_bytes()).hexdigest(),
        policy_code_sha256={str(p): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [Path(__file__), Path('detector/service.py'), Path('voice_detection/audio.py')]},
        limitations=[
            'Same development cohort, not independent evidence.',
            'Uses saved GPU predictions for identical waveform crops; actual Django CPU outputs may differ slightly.',
            'Does not measure website CPU latency or recalibrate model probabilities.',
            'Human review is a flag only; no human labels or post-review accuracy are assumed.',
            'Validation rejections are not counted as successful classifications.',
        ], models={})
    if protocol.get('external_locked_protocol'):
        report['limitations'][0] = 'External evaluation cohort, fixed before prediction; see the locked external protocol and overlap audit.'
    for model in ['transfer', 'cnn']:
        data = [r for r in output if r['model'] == model]
        mask = np.array([not r['needs_review'] for r in data])
        scores = [r['mean_score'] for r in data]
        counters = Counter(reason for row in data for reason in row['review_reasons'].split(' | ') if reason)
        accepted = summarize(data, scores, mask)
        accepted['errors'] = sum(not r['needs_review'] and (r['mean_score'] >= .5) != r['label'] for r in data)
        report['models'][model] = dict(eligible_recordings=len(data),
            accepted_coverage_per_entire_cohort=int(mask.sum())/len(by_id),
            all_eligible_raw_mean=summarize(data, scores, np.ones(len(data), dtype=bool)),
            website_automatic=accepted, review_reason_counts=dict(counters))
    (base/'website_policy.json').write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')
    with (base/'website_policy_recordings.csv').open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(output[0])); w.writeheader(); w.writerows(output)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    main(parser.parse_args().input)
