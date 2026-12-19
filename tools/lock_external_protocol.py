"""Record external evaluation choices before any external model predictions."""
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

BASE = Path('artifacts/external_itw_20261210')
RUN = Path('artifacts/runs/20261205_101420_772501/checkpoints')
target = BASE/'locked_protocol.json'
if target.exists():
    raise SystemExit('Protocol already exists; it will not be overwritten.')
with Path('artifacts/research/window_dev_full_20261209/recordings.csv').open(newline='') as f:
    dev = list(csv.DictReader(f))
thresholds = {}
for model in ['transfer', 'cnn']:
    rows = [r for r in dev if r['model']==model]
    n = sum(int(r['unique_views']) >= 2 and r['votes_disagree']=='False' and float(r['score_range']) <= .2 for r in rows)
    thresholds[model] = {}
    for key in ['center_score', 'mean_score']:
        margins = sorted([abs(float(r[key])-.5) for r in rows], reverse=True)
        threshold = .5 if n == 0 else 0 if n == len(rows) else (margins[n-1]+margins[n])/2
        thresholds[model][key] = threshold
protocol = dict(
    locked_utc=datetime.now(timezone.utc).isoformat(),
    status='Locally recorded before external audio download and all external model predictions; not external preregistration',
    study='External English temporal-window evaluation, fixed XMAD-trained models',
    dataset='Entire published Modulate 1000-clip balanced In-the-Wild subset; not the full original 31,779-clip benchmark',
    repository='modulate/svd-eval-in-the-wild', revision='07b416f19f8f69a9ce05f8d43d0420d2c1f4bc22',
    source_manifest_sha256=hashlib.sha256((BASE/'manifest.csv').read_bytes()).hexdigest(),
    selection='All 1000 published entries; subset drawn upstream with seed 0, 500 per class; no selection based on our model predictions',
    primary_model='transfer', secondary_model='cnn',
    checkpoints={m:dict(path=str((RUN/f'{m}.pt').resolve()),sha256=hashlib.sha256((RUN/f'{m}.pt').read_bytes()).hexdigest()) for m in ['transfer','cnn']},
    primary_comparison='Balanced error rate, unique-window arithmetic mean minus centre-only, all eligible recordings, raw Fake threshold 0.5',
    preprocessing=dict(sample_rate=16000,channels=1,seconds=4,positions=['start','center','end'],short_audio='repeat; exact duplicate waveforms count once'),
    research_silence_policy='Original centre loader rejects silent centre; start/end edge loader retains silent edges as in development. Report all validation failures; website has a separate shared-loader replay.',
    exclusions='Exclude only missing/invalid audio or an exact centre/start/end model input matching any cached XMAD centre-input hash; list every exclusion; never exclude based on prediction correctness',
    overlap_limits='No identity mapping links CommonVoice anonymous IDs to public-figure names. Speaker identity disjointness and pretrained-corpus contamination cannot be established. Exact hashes do not rule out transformed or partial overlap.',
    primary_uncertainty='Paired speaker-cluster percentile bootstrap, seed 42, 2000 replicates; same speaker includes both labels; conditional on fixed checkpoints',
    secondary_stability_cutoff=.2,
    stability_cutoffs=[0,.05,.1,.2,1.0],
    fixed_mean_margin_cutoffs=[0,.1,.2,.3,.4],
    development_fitted_margin_thresholds=thresholds,
    secondary_controls='Centre and mean margins at development-fixed thresholds; also label-free cohort-ranked controls at matched accepted counts, explicitly cohort-dependent',
    duration_groups=['at most 4 seconds','over 4 to 8 seconds','over 8 seconds'],
    metrics=['accuracy','precision_fake','recall_fake','f1_fake','macro_f1','ROC_AUC','balanced_error','confusion_matrix','class-specific false alarms and misses','coverage','accepted-set error','review rate by class','warm batch-one GPU loading and inference mean/p95'],
    forbidden_updates='No training, threshold changes, score inversion, model selection or data selection after external predictions; report null or adverse results',
    license_notice='Subset card says CC BY-SA 4.0; original Fraunhofer webpage says CC BY-NC 4.0. Record discrepancy, restrict to academic evaluation and exclude audio from redistribution package.',
    prior_exposure='Original XMAD test scores and full development study already observed; no external In-the-Wild predictions from these checkpoints observed before this lock.',
)
target.write_text(json.dumps(protocol,indent=2,allow_nan=False),encoding='utf-8')
print(target)
print(json.dumps(thresholds,indent=2))
