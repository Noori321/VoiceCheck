"""Transparent post-pilot comparisons; never changes the original pilot protocol."""
from pathlib import Path
from datetime import datetime, timezone
import csv,json,hashlib
from voice_detection.window_research import review_mask,summarize

base=Path('artifacts/research/window_dev_pilot_20261209')
with (base/'recordings.csv').open() as f:raw=list(csv.DictReader(f))
rows=[]
for r in raw:
    r['label']=int(r['label']);r['unique_views']=int(r['unique_views'])
    r['votes_disagree']=r['votes_disagree']=='True'
    for name in ['mean_score','center_score','score_range','duration']:r[name]=float(r[name])
    rows.append(r)
results=[]
for model in ['cnn','transfer']:
    data=[r for r in rows if r['model']==model]
    accepted=review_mask(data,'stability',.2);count=int(accepted.sum())
    for key in ['center_score','mean_score']:
        # Rank uses no labels. Hash breaks equal-score ties without lexical class ordering.
        order=sorted(range(len(data)),key=lambda i:(-abs(data[i][key]-.5),hashlib.sha256(data[i]['id'].encode()).hexdigest()))
        chosen=set(order[:count]);mask=[i in chosen for i in range(len(data))]
        results.append(dict(model=model,policy=f'matched_coverage_{key}',**summarize(data,[r[key] for r in data],mask)))
out=dict(created_utc=datetime.now(timezone.utc).isoformat(),
    analysis_status='Post-pilot exploratory comparator; added after original pilot finished, not a prospective preregistration',
    original_protocol_sha256=hashlib.sha256((base/'protocol.json').read_bytes()).hexdigest(),
    rule='Match accepted count of stability cutoff 0.2; rank by absolute distance from 0.5 without labels',results=results)
(base/'post_pilot_comparators.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out,indent=2))
