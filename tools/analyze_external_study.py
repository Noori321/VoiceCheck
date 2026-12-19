"""Analyze external predictions using the prospectively locked local protocol."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import numpy as np
from tools.analyze_window_study import metrics, matched_mask, cluster_interval
from voice_detection.window_research import review_mask

def main(base):
    run = json.loads((base/'protocol.json').read_text())
    if run['status'] != 'complete': raise ValueError('External scoring is incomplete.')
    locked_path=Path(run['external_locked_protocol'])
    if hashlib.sha256(locked_path.read_bytes()).hexdigest()!=run['external_locked_protocol_sha256']:
        raise ValueError('Locked external design changed.')
    locked=json.loads(locked_path.read_text())
    with (base/'recordings.csv').open(newline='',encoding='utf-8') as f: rows=list(csv.DictReader(f))
    for r in rows:
        for k in ['label','unique_views']:r[k]=int(r[k])
        r['votes_disagree']=r['votes_disagree']=='True'
        for k in ['center_score','start_score','end_score','mean_score','score_range','duration','center_ms','multi_ms']:r[k]=float(r[k])
    result=dict(created_utc=datetime.now(timezone.utc).isoformat(),scope='external',
        study=locked['study'],primary_model='transfer',secondary_model='cnn',
        status='Completed external evaluation of fixed checkpoints and policies; no external fitting; locally timestamped design, not external preregistration',
        locked_protocol_sha256=run['external_locked_protocol_sha256'],
        score_file_sha256=hashlib.sha256((base/'recordings.csv').read_bytes()).hexdigest(),
        limitations=[locked['overlap_limits'],locked['license_notice'],
            'Only the complete published balanced 1,000-clip subset, not the full In-the-Wild benchmark. It does not estimate the natural prevalence of deepfakes.',
            'One fixed training seed and checkpoint per model; speaker-cluster bootstrap is conditional sampling uncertainty.',
            'Research stability policy differs from website near-cutoff and silent-crop rules; website replay reported separately.',
            'Matched-count policies use test-cohort score ranking without labels; development-fixed thresholds are the deployable controls.',
            'Timing includes warm sequential batch-one decoding, preprocessing and inference on GPU; upload and initial model loading excluded.',
            'Exact-input hashes cannot rule out near duplicates, overlapping source segments or pretraining contamination.',
        ],models={})
    flat=[]
    for model in ['transfer','cnn']:
        data=[r for r in rows if r['model']==model]
        if len(data)!=run['recordings'] or len({r['id'] for r in data})!=len(data): raise ValueError('Scoring cohort mismatch.')
        if any(not np.isfinite(r[k]) or not 0<=r[k]<=1 for r in data for k in ['center_score','start_score','end_score','mean_score']): raise ValueError('Invalid probability.')
        all_mask=np.ones(len(data),dtype=bool)
        center=metrics(data,'center_score',all_mask);mean=metrics(data,'mean_score',all_mask)
        policies=[]
        for cutoff in locked['stability_cutoffs']:
            mask=review_mask(data,'stability',cutoff);n=int(mask.sum())
            policies.append(dict(policy='stability',cutoff=cutoff,**metrics(data,'mean_score',mask)))
            for key in ['center_score','mean_score']:
                policies.append(dict(policy='matched_margin_'+key,cutoff=cutoff,**metrics(data,key,matched_mask(data,key,n))))
        for key,threshold in locked['development_fitted_margin_thresholds'][model].items():
            mask=[abs(r[key]-.5)>=threshold for r in data]
            policies.append(dict(policy='dev_fixed_margin_'+key,cutoff=threshold,**metrics(data,key,mask)))
        for cutoff in locked['fixed_mean_margin_cutoffs']:
            policies.append(dict(policy='mean_margin_fixed',cutoff=cutoff,
                **metrics(data,'mean_score',review_mask(data,'confidence',cutoff))))
        duration=[]
        for name,select in [('at_most_4_seconds',lambda r:r['duration']<=4),
                            ('over_4_at_most_8_seconds',lambda r:4<r['duration']<=8),
                            ('over_8_seconds',lambda r:r['duration']>8)]:
            group=[r for r in data if select(r)]
            if not group:duration.append(dict(group=name,recordings=0));continue
            duration.append(dict(group=name,
                center=metrics(group,'center_score',np.ones(len(group),dtype=bool)),
                mean=metrics(group,'mean_score',np.ones(len(group),dtype=bool)),
                stability_02=metrics(group,'mean_score',review_mask(group,'stability',.2))))
        interval=cluster_interval(data,'speaker',iterations=2000)
        interval['caveat']='Paired resampling of external speakers, conditional on the fixed XMAD checkpoints; neither a training-seed uncertainty estimate nor proof of speaker independence from pretraining.'
        result['models'][model]=dict(recordings=len(data),speakers=len({r['speaker'] for r in data}),
            center=center,mean=mean,mean_minus_center_balanced_error=mean['balanced_error']-center['balanced_error'],
            corrected_errors=sum((r['center_score']>=.5)!=r['label'] and (r['mean_score']>=.5)==r['label'] for r in data),
            introduced_errors=sum((r['center_score']>=.5)==r['label'] and (r['mean_score']>=.5)!=r['label'] for r in data),
            fewer_than_two_unique_windows=sum(r['unique_views']<2 for r in data),
            disagreeing_window_votes=sum(r['votes_disagree'] for r in data),
            paired_bootstrap=[interval],policies=policies,duration_groups=duration,
            latency={k:dict(mean_ms=float(np.mean([r[k] for r in data])),p95_ms=float(np.quantile([r[k] for r in data],.95))) for k in ['center_ms','multi_ms']})
        for p in [dict(policy='center',cutoff=None,**center),dict(policy='mean',cutoff=None,**mean)]+policies:
            flat.append(dict(model=model,**{k:v for k,v in p.items() if not isinstance(v,(list,dict))}))
    (base/'analysis.json').write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf-8')
    with (base/'comparison.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(flat[0]));w.writeheader();w.writerows(flat)
    lines=[result['study'],result['status'],'']
    for model,r in result['models'].items():
        lines.append(model.upper())
        for k in ['center','mean']:
            m=r[k];lines.append(f"{k}: accuracy {m['accepted_accuracy']:.4%}, errors {m['errors']}/{m['recordings']}, precision {m['precision_fake']:.4%}, recall {m['recall_fake']:.4%}, F1 {m['f1_fake']:.4%}, AUC {m['all_scores_roc_auc']:.6f}, CM {m['accepted_confusion_matrix']}")
        lines.append(f"Corrected {r['corrected_errors']}; introduced {r['introduced_errors']}; balanced-error mean-minus-centre {r['mean_minus_center_balanced_error']:.6f}")
        lines.append('Speaker-cluster 95% interval '+str(r['paired_bootstrap'][0]['mean_minus_center_balanced_error_95_percentile_interval']))
        for p in r['policies']:
            if p['cutoff']==.2 or p['policy'].startswith('dev_fixed'):
                lines.append(f"{p['policy']} cutoff {p['cutoff']}: accepted {p['accepted']}, coverage {p['coverage']:.4%}, errors {p['errors']}, risk {p['accepted_error']}")
        lines.append('Latency '+str(r['latency']));lines.append('')
    lines.extend(result['limitations'])
    (base/'results.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8');print('\n'.join(lines))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',type=Path,required=True)
    main(p.parse_args().input)
