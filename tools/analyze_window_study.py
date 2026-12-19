"""Analyze fixed temporal-window experiments without tuning model weights or cutoffs.

Usage: python -m tools.analyze_window_study --input artifacts/research/window_dev_full_20261209
"""
import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sklearn.metrics import f1_score, precision_score, recall_score

from voice_detection.window_research import review_mask, summarize


def metrics(rows, key, mask):
    mask = np.asarray(mask, dtype=bool)
    result = summarize(rows, [r[key] for r in rows], mask)
    y = np.array([r['label'] for r in rows])[mask]
    p = np.array([r[key] >= .5 for r in rows])[mask]
    cm = result['accepted_confusion_matrix']
    result.update(
        errors=int((y != p).sum()),
        precision_fake=float(precision_score(y, p, zero_division=0)) if len(y) else None,
        recall_fake=float(recall_score(y, p, zero_division=0)) if len(y) else None,
        f1_fake=float(f1_score(y, p, zero_division=0)) if len(y) else None,
        balanced_error=float(np.mean([cm[0][1] / sum(cm[0]), cm[1][0] / sum(cm[1])]))
        if sum(cm[0]) and sum(cm[1]) else None,
    )
    return result


def matched_mask(rows, key, count):
    # Equal score ties are resolved without using labels or lexical class order.
    order = sorted(range(len(rows)), key=lambda i: (
        -abs(rows[i][key] - .5), hashlib.sha256(rows[i]['id'].encode()).hexdigest()))
    mask = np.zeros(len(rows), dtype=bool)
    mask[order[:count]] = True
    return mask


def cluster_interval(rows, unit, iterations=2000):
    """Paired percentile bootstrap, clustered by speaker or original source pair.

    Both predictions are held together; weights/checkpoint selection are fixed.
    This estimates conditional sampling uncertainty, not training variability.
    """
    grouped = defaultdict(lambda: np.zeros(6))
    for row in rows:
        label = row['label']
        totals = grouped[row[unit]]
        totals[label] += 1
        totals[2 + label] += (row['center_score'] >= .5) != label
        totals[4 + label] += (row['mean_score'] >= .5) != label
    a = np.array(list(grouped.values()))
    rng = np.random.default_rng(42)
    differences = []
    # Batches avoid allocating a large (replicates x pairs x statistics) array.
    for start in range(0, iterations, 100):
        indices = rng.integers(0, len(a), (min(100, iterations-start), len(a)))
        t = a[indices].sum(axis=1)
        valid = (t[:, :2] > 0).all(axis=1)
        t = t[valid]
        differences.extend((.5 * ((t[:, 4]-t[:, 2])/t[:, 0] +
                                  (t[:, 5]-t[:, 3])/t[:, 1])).tolist())
    return dict(unit=unit, clusters=len(a), seed=42, iterations=iterations,
                valid_replicates=len(differences),
                mean_minus_center_balanced_error_95_percentile_interval=
                np.quantile(differences, [.025, .975]).tolist(),
                caveat='Conditional on this selected trained checkpoint; development data was used for checkpoint selection. Not independent confirmation.')


def analyze(base):
    protocol = json.loads((base/'protocol.json').read_text())
    if protocol['status'] != 'complete':
        raise ValueError('The scoring run must finish successfully before analysis.')
    with (base/'recordings.csv').open(newline='', encoding='utf-8') as f:
        raw = list(csv.DictReader(f))
    for row in raw:
        for key in ['label', 'unique_views']:
            row[key] = int(row[key])
        row['votes_disagree'] = row['votes_disagree'] == 'True'
        for key in ['duration', 'center_score', 'start_score', 'end_score',
                    'mean_score', 'score_range', 'center_ms', 'multi_ms']:
            row[key] = float(row[key])
    fixed_path = Path('artifacts/research/protocol_v1_20261209.json')
    fixed = json.loads(fixed_path.read_text())
    if protocol['manifest_sha256'] != fixed['development_manifest_sha256']:
        raise ValueError('Development manifest does not match the recorded design.')
    if protocol['checkpoint_sha256']['transfer'] != fixed['model_checkpoint_sha256']:
        raise ValueError('Primary checkpoint does not match the recorded design.')
    report = dict(created_utc=datetime.now(timezone.utc).isoformat(),
        study='Full development temporal-window analysis',
        primary_model='transfer', secondary_model='cnn',
        status='Exploratory development evidence; not an independent test or publication acceptance claim',
        scoring_protocol_sha256=hashlib.sha256((base/'protocol.json').read_bytes()).hexdigest(),
        fixed_design_sha256=hashlib.sha256(fixed_path.read_bytes()).hexdigest(),
        score_file_sha256=hashlib.sha256((base/'recordings.csv').read_bytes()).hexdigest(),
        analysis_code_sha256={str(p): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [Path(__file__), Path('voice_detection/window_research.py')]},
        limitations=[
            'The pilot informed the design. Development data also selected the existing checkpoints.',
            'Existing original in-domain and out-of-domain test scores were already inspected.',
            'A new external English test with overlap checks is still required for confirmation.',
            'Window crops overlap; duplicate waveforms count once. Scores are uncalibrated.',
            'Research stability rule is not the full website policy: the site additionally reviews near-cutoff and silent windows.',
            'The research edge loader does not reject silent edge windows; website scores may therefore differ on such recordings.',
            'All-recording AUC includes reviewed recordings and must not be read as accepted-only performance.',
            'Timing is warm sequential batch-one loading plus inference, with reused duplicate windows, not isolated pure inference or a Django CPU benchmark.',
            'Matched-count margin policies use this cohort score ranking; deployment would need a separately fixed score threshold.',
            'Bootstrap is descriptive, conditional on one trained checkpoint, and does not include training-seed variability.',
        ], models={})
    flat = []
    for model in ['transfer', 'cnn']:
        rows = [r for r in raw if r['model'] == model]
        ids = [r['id'] for r in rows]
        if len(ids) != len(set(ids)) or len(rows) != protocol['recordings']:
            raise ValueError('Duplicate or missing recordings.')
        if any(not np.isfinite(r[k]) or not 0 <= r[k] <= 1
               for r in rows for k in ['center_score', 'start_score', 'end_score', 'mean_score']):
            raise ValueError('Invalid probability.')
        all_mask = np.ones(len(rows), dtype=bool)
        center = metrics(rows, 'center_score', all_mask)
        mean = metrics(rows, 'mean_score', all_mask)
        policies = []
        for cutoff in fixed['stability_rule']['cutoffs']:
            mask = review_mask(rows, 'stability', cutoff)
            count = int(mask.sum())
            policies.append(dict(policy='stability', cutoff=cutoff, **metrics(rows, 'mean_score', mask)))
            for key in ['center_score', 'mean_score']:
                policies.append(dict(policy='matched_margin_'+key, cutoff=cutoff,
                    **metrics(rows, key, matched_mask(rows, key, count))))
        for cutoff in fixed['confidence_cutoffs']:
            policies.append(dict(policy='mean_margin_fixed', cutoff=cutoff,
                **metrics(rows, 'mean_score', review_mask(rows, 'confidence', cutoff))))
        duration = []
        for name, select in [
            ('at_most_4_seconds', lambda r: r['duration'] <= 4),
            ('over_4_at_most_8_seconds', lambda r: 4 < r['duration'] <= 8),
            ('over_8_seconds', lambda r: r['duration'] > 8),
        ]:
            subset = [r for r in rows if select(r)]
            if not subset:
                duration.append(dict(group=name, recordings=0)); continue
            duration.append(dict(group=name, center=metrics(subset, 'center_score', np.ones(len(subset), dtype=bool)),
                mean=metrics(subset, 'mean_score', np.ones(len(subset), dtype=bool)),
                stability_02=metrics(subset, 'mean_score', review_mask(subset, 'stability', .2))))
        fixed_errors = sum((r['center_score'] >= .5) != r['label'] and
                           (r['mean_score'] >= .5) == r['label'] for r in rows)
        introduced = sum((r['center_score'] >= .5) == r['label'] and
                         (r['mean_score'] >= .5) != r['label'] for r in rows)
        latency = {key: dict(mean_ms=float(np.mean([r[key] for r in rows])),
                             p95_ms=float(np.quantile([r[key] for r in rows], .95)))
                   for key in ['center_ms', 'multi_ms']}
        report['models'][model] = dict(recordings=len(rows), pairs=len({r['pair_id'] for r in rows}),
            speakers=len({r['speaker'] for r in rows}), center=center, mean=mean,
            mean_minus_center_balanced_error=mean['balanced_error']-center['balanced_error'],
            corrected_errors=fixed_errors, introduced_errors=introduced,
            fewer_than_two_unique_windows=sum(r['unique_views'] < 2 for r in rows),
            disagreeing_window_votes=sum(r['votes_disagree'] for r in rows),
            policies=policies, duration_groups=duration, latency=latency,
            paired_bootstrap=[cluster_interval(rows, unit) for unit in ['speaker', 'pair_id']])
        for policy in [dict(policy='center', cutoff=None, **center), dict(policy='mean', cutoff=None, **mean)] + policies:
            flat.append(dict(model=model, **{k: v for k,v in policy.items() if not isinstance(v, (list,dict))}))
    (base/'analysis.json').write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')
    with (base/'comparison.csv').open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(flat[0])); w.writeheader(); w.writerows(flat)
    lines = [report['study'], report['status'], '', 'Fake is the positive class; threshold = 0.5.',
             'Confusion matrix rows = actual Real/Fake; columns = predicted Real/Fake.', '']
    for name, r in report['models'].items():
        lines.extend([name.upper(), f"Recordings: {r['recordings']}; pairs: {r['pairs']}; speakers: {r['speakers']}"])
        for key in ['center', 'mean']:
            m = r[key]
            lines.append(f"{key}: errors {m['errors']}/{m['recordings']}; accuracy {m['accepted_accuracy']:.4%}; "
                f"precision {m['precision_fake']:.4%}; recall {m['recall_fake']:.4%}; Fake F1 {m['f1_fake']:.4%}; macro F1 {m['accepted_macro_f1']:.4%}; "
                f"balanced error {m['balanced_error']:.4%}; AUC {m['all_scores_roc_auc']:.6f}; CM {m['accepted_confusion_matrix']}")
        lines.append(f"Averaging corrected {r['corrected_errors']} errors and introduced {r['introduced_errors']} new errors.")
        for p in r['policies']:
            if p['cutoff'] == .2 and p['policy'] != 'mean_margin_fixed':
                risk = 'undefined' if p['accepted_error'] is None else f"{p['accepted_error']:.4%}"
                lines.append(f"{p['policy']}, stability cutoff 0.2 matched count: accepted {p['accepted']}; "
                    f"coverage {p['coverage']:.4%}; errors {p['errors']}; accepted error {risk}; "
                    f"real review {p['real_review_rate']:.4%}; fake review {p['fake_review_rate']:.4%}")
        lines.append('Warm loading + inference latency: '+json.dumps(r['latency']))
        lines.append('Speaker-cluster 95% interval, mean-minus-center balanced error: '+
                     str(r['paired_bootstrap'][0]['mean_minus_center_balanced_error_95_percentile_interval']))
        lines.append('')
    lines.extend(['LIMITATIONS'] + report['limitations'])
    (base/'results.txt').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    print('\n'.join(lines))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    analyze(parser.parse_args().input)
