"""Exploratory crop-stability study. Does not modify training or the web verdict.

Example: python -m voice_detection.window_research --pairs 64 --output artifacts/research/window_dev_pilot
Only development data is used by default. Thresholds are fixed before this pilot,
not chosen by looking at held-out test labels. Outputs are not publication claims.
"""
import argparse
import csv
import hashlib
import json
import random
import sys
from collections import defaultdict
from datetime import datetime, timezone
from math import gcd
from pathlib import Path
from time import perf_counter

import numpy as np
import soundfile as sf
import torch
from scipy.signal import resample_poly
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, roc_auc_score
from tqdm import tqdm
from .audio import load_audio
from .pipeline import load_checkpoint, synchronize


def edge_audio(path, seconds, end=False):
    """Bounded start/end decode, matching load_audio's resample/repeat convention."""
    with sf.SoundFile(path) as stream:
        rate=stream.samplerate
        frames=min(len(stream),round(seconds*rate))
        stream.seek(max(0,len(stream)-frames) if end else 0)
        audio=stream.read(frames,dtype='float32',always_2d=True).mean(axis=1)
    if not len(audio) or not np.isfinite(audio).all():
        raise ValueError('Invalid audio window')
    if rate!=16000:
        d=gcd(rate,16000);audio=resample_poly(audio,16000//d,rate//d)
    target=round(seconds*16000)
    audio=np.tile(audio,int(np.ceil(target/len(audio))))[:target]
    return torch.from_numpy(np.ascontiguousarray(audio,dtype=np.float32))


def select_pairs(rows, count, seed):
    grouped=defaultdict(list)
    for row in rows:grouped[row['pair_id']].append(row)
    if any(len(group)!=2 or {int(r['label']) for r in group}!={0,1} for group in grouped.values()):
        raise ValueError('Each source pair must contain exactly one Real and one Fake recording.')
    pairs=sorted(grouped)
    random.Random(seed).shuffle(pairs)
    if count<1 or count>len(pairs):raise ValueError(f'Choose 1..{len(pairs)} pairs')
    return [r for pair in pairs[:count] for r in sorted(grouped[pair],key=lambda r:int(r['label']))]


def review_mask(records, rule, cutoff):
    if rule=='all':return np.ones(len(records),dtype=bool)
    if rule=='confidence':return np.array([abs(r['mean_score']-.5)>=cutoff for r in records])
    if rule=='stability':
        return np.array([r['unique_views']>=2 and not r['votes_disagree'] and r['score_range']<=cutoff for r in records])
    raise ValueError(rule)


def summarize(records, scores, accepted):
    truth=np.array([int(r['label']) for r in records]);pred=np.array(scores)>=.5
    accepted=np.asarray(accepted,dtype=bool)
    real=truth==0;fake=truth==1
    errors=pred!=truth
    n=int(accepted.sum())
    return dict(recordings=len(truth),accepted=n,coverage=float(accepted.mean()),
        accepted_error=float(errors[accepted].mean()) if n else None,
        accepted_accuracy=float(accuracy_score(truth[accepted],pred[accepted])) if n else None,
        accepted_macro_f1=float(f1_score(truth[accepted],pred[accepted],average='macro',labels=[0,1],zero_division=0)) if n else None,
        accepted_confusion_matrix=confusion_matrix(truth[accepted],pred[accepted],labels=[0,1]).tolist() if n else [[0,0],[0,0]],
        automatic_false_fake_per_all_real=float((accepted&real&pred).sum()/real.sum()) if real.any() else None,
        false_fake_per_accepted_real=float((accepted&real&pred).sum()/(accepted&real).sum()) if (accepted&real).any() else None,
        automatic_false_real_per_all_fake=float((accepted&fake&~pred).sum()/fake.sum()) if fake.any() else None,
        real_review_rate=float((~accepted&real).sum()/real.sum()) if real.any() else None,
        fake_review_rate=float((~accepted&fake).sum()/fake.sum()) if fake.any() else None,
        all_scores_roc_auc=float(roc_auc_score(truth,scores)) if real.any() and fake.any() else None,
        auc_note='All recordings, including reviewed recordings; AUC is not an accepted-only score.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',default='artifacts/xmad_en/manifests/dev.csv')
    p.add_argument('--checkpoints',default='artifacts/runs/20261205_101420_772501/checkpoints')
    p.add_argument('--pairs',type=int,default=64)
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--device',default='cuda' if torch.cuda.is_available() else 'cpu')
    p.add_argument('--output',required=True)
    p.add_argument('--external-protocol', help='Locked external protocol; score all audited manifest rows without assuming real/fake source pairs')
    args=p.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    with Path(args.manifest).open(newline='',encoding='utf-8') as f:
        manifest_rows=list(csv.DictReader(f))
    locked=None
    if args.external_protocol:
        locked=json.loads(Path(args.external_protocol).read_text())
        audit=json.loads((Path(args.external_protocol).parent/'audit_summary.json').read_text())
        if hashlib.sha256(Path(args.manifest).read_bytes()).hexdigest()!=audit['input_manifest_sha256']:
            raise ValueError('External audited manifest mismatch')
        for name in ['cnn','transfer']:
            if hashlib.sha256((Path(args.checkpoints)/f'{name}.pt').read_bytes()).hexdigest()!=locked['checkpoints'][name]['sha256']:
                raise ValueError('Checkpoint changed after external protocol lock')
        rows=sorted(manifest_rows,key=lambda r:hashlib.sha256(r['id'].encode()).hexdigest())
    else:
        rows=select_pairs(manifest_rows,args.pairs,args.seed)
    protocol=dict(created_utc=datetime.now(timezone.utc).isoformat(),status='running',study='Exploratory temporal-window stability, not a novel-method or publication claim',
        manifest=str(Path(args.manifest).resolve()),manifest_sha256=hashlib.sha256(Path(args.manifest).read_bytes()).hexdigest(),
        selection='Uniform seeded sample of complete source pairs; no filtering for correctness or duration',seed=args.seed,source_pairs=args.pairs,recordings=len(rows),
        models=['cnn','transfer'],checkpoint_dir=str(Path(args.checkpoints).resolve()),
        positions=['start','center','end'],binary_threshold=.5,stability_cutoffs=[0,.05,.10,.20,1.0],confidence_cutoffs=[0,.1,.2,.3,.4],
        short_audio='Fewer than two unique windows must be reviewed by stability rule; report this coverage loss explicitly',
        prior_test_exposure='Original in-domain and cross-domain results were already inspected. Future reuse is exploratory, not a new untouched test.',
        notes='Scores are not calibrated confidence. Compare confidence-only and stability policies at matched coverage in a later locked analysis. Same-file crops overlap and are not independent.',
        timing='Warm sequential batch-one CUDA/CPU pilot; multi time includes center plus additional view loads/forwards, reused duplicate views; not a fresh independent latency benchmark.')
    status_path=out/'protocol.json';status_path.write_text(json.dumps(protocol,indent=2))
    if locked:
        protocol.update(study='Locked external temporal-window evaluation',
            source_pairs=None,selection=locked['selection'],
            prior_test_exposure=locked['prior_exposure'],
            external_locked_protocol=str(Path(args.external_protocol).resolve()),
            external_locked_protocol_sha256=hashlib.sha256(Path(args.external_protocol).read_bytes()).hexdigest(),
            notes='External cohort was not used for model or threshold selection. Matched-count ranking is label-free and cohort-dependent. See locked external protocol for all policies and limitations.')
        status_path.write_text(json.dumps(protocol,indent=2))
    torch.set_num_threads(4);device=torch.device(args.device)
    results=[];summaries=[]
    try:
        for model_name in ['cnn','transfer']:
            checkpoint=Path(args.checkpoints)/f'{model_name}.pt'
            protocol.setdefault('checkpoint_sha256',{})[model_name]=hashlib.sha256(checkpoint.read_bytes()).hexdigest()
            status_path.write_text(json.dumps(protocol,indent=2))
            model,metadata=load_checkpoint(checkpoint,device)
            seconds=float(metadata['seconds'])
            records=[]
            with torch.inference_mode():
                warm=load_audio(rows[0]['path'],seconds).unsqueeze(0).to(device)
                for _ in range(3):model(warm)
                synchronize(device)
                for row in tqdm(rows,desc=f'Window study {model_name}',file=sys.stdout):
                    with sf.SoundFile(row['path']) as stream:duration=len(stream)/stream.samplerate
                    synchronize(device);start=perf_counter()
                    center=load_audio(row['path'],seconds)
                    center_score=float(model(center.unsqueeze(0).to(device)).softmax(1)[0,1].item())
                    synchronize(device);center_ms=(perf_counter()-start)*1000
                    unique=[center];scores=[center_score];position_scores={'center':center_score}
                    for position in ['start','end']:
                        audio=edge_audio(row['path'],seconds,end=position=='end')
                        match=next((i for i,x in enumerate(unique) if torch.equal(x,audio)),None)
                        if match is None:
                            score=float(model(audio.unsqueeze(0).to(device)).softmax(1)[0,1].item())
                            unique.append(audio);scores.append(score)
                        else:score=scores[match]
                        position_scores[position]=score
                    synchronize(device);multi_ms=(perf_counter()-start)*1000
                    record=dict(model=model_name,id=row['id'],pair_id=row['pair_id'],speaker=row['speaker'],label=int(row['label']),duration=duration,
                        **{f'{k}_score':v for k,v in position_scores.items()},mean_score=float(np.mean(scores)),score_range=max(scores)-min(scores),
                        unique_views=len(unique),votes_disagree=min(scores)<.5<=max(scores),center_ms=center_ms,multi_ms=multi_ms)
                    records.append(record);results.append(record)
            center=[r['center_score'] for r in records];mean=[r['mean_score'] for r in records]
            for rule,cutoffs in [('center',[None]),('all',[None]),('confidence',protocol['confidence_cutoffs']),('stability',protocol['stability_cutoffs'])]:
                for cutoff in cutoffs:
                    accepted=review_mask(records,'all' if rule=='center' else rule,cutoff)
                    summaries.append(dict(model=model_name,rule=rule,cutoff=cutoff,**summarize(records,center if rule=='center' else mean,accepted)))
            del model
        with (out/'recordings.csv').open('w',newline='',encoding='utf-8') as f:
            w=csv.DictWriter(f,fieldnames=list(results[0]));w.writeheader();w.writerows(results)
        (out/'metrics.json').write_text(json.dumps(summaries,indent=2))
        protocol.update(status='complete',completed_utc=datetime.now(timezone.utc).isoformat(),summary_rows=len(summaries))
        status_path.write_text(json.dumps(protocol,indent=2))
        print(json.dumps([m for m in summaries if m['rule'] in ['center','all']],indent=2))
    except Exception:
        protocol['status']='failed';status_path.write_text(json.dumps(protocol,indent=2));raise


if __name__=='__main__':main()
