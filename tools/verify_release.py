"""Verify the isolated release environment, model integrity and real Django uploads."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]

def run(command):
    result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace')
    if result.returncode:
        raise RuntimeError('Verification command failed: '+' '.join(command)+'\n'+result.stdout+result.stderr)
    return dict(command=command,exit_code=result.returncode,stdout=result.stdout,stderr=result.stderr)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--samples',type=Path,default=ROOT/'demo_samples')
    args=p.parse_args()
    os.environ.setdefault('DJANGO_SETTINGS_MODULE','webapp.settings')
    models=ROOT/'artifacts/runs/20261205_101420_772501/checkpoints'
    os.environ['VOICE_CHECKPOINT_DIR']=str(models)
    sys.path.insert(0,str(ROOT))
    report=dict(started_utc=datetime.now(timezone.utc).isoformat(),python=sys.version,python_executable=sys.executable,
        environment='isolated CPU release environment',
        versions={name:importlib.metadata.version(name) for name in ['Django','torch','torchaudio','numpy','scipy','soundfile','scikit-learn','matplotlib','tqdm']})
    report['dependency_check']=run([sys.executable,'-m','pip','check'])
    report['django_tests']=run([sys.executable,'manage.py','test','detector','--verbosity','1'])
    report['research_tests']=run([sys.executable,'-m','unittest','tests.test_window_analysis','tests.test_window_research','tests.test_xmad'])
    report['model_sha256']={name:hashlib.sha256((models/f'{name}.pt').read_bytes()).hexdigest() for name in ['cnn','transfer']}
    import django
    django.setup()
    from django.test import Client
    from django.test.utils import setup_test_environment
    from django.core.files.uploadedfile import SimpleUploadedFile
    setup_test_environment()
    client=Client()
    response=client.get('/')
    assert response.status_code==200
    assert b'Experimental research scores' in response.content
    uploads=[]
    for path in sorted(args.samples.glob('*.wav')):
        response=client.post('/',dict(model='transfer',analysis_mode='multi',
            audio=SimpleUploadedFile(path.name,path.read_bytes(),content_type='audio/wav')))
        assert response.status_code==200 and response.context['error'] is None
        results=response.context['results'];assert len(results)==1
        r=results[0]
        assert r['smoke_model'] is False and r['analysis_mode']=='multi'
        assert len(r['windows'])==3
        uploads.append(dict(file=path.name,raw_label=r['label'],needs_review=r['needs_review'],
            unique_windows=r['unique_windows'],fake_score_percent=r['fake_probability'],cpu_processing_ms=r['inference_ms']))
    if len(uploads)!=4:raise ValueError('Expected four fixed demonstration recordings.')
    path=args.samples/'in_domain_real.wav'
    response=client.post('/',dict(model='both',analysis_mode='multi',audio=SimpleUploadedFile(path.name,path.read_bytes(),content_type='audio/wav')))
    assert response.status_code==200 and response.context['error'] is None
    assert {r['model'] for r in response.context['results']}=={'cnn','transfer'}
    response=client.post('/',dict(model='transfer',analysis_mode='center',audio=SimpleUploadedFile(path.name,path.read_bytes(),content_type='audio/wav')))
    assert response.status_code==200 and response.context['error'] is None
    response=client.post('/',dict(model='transfer',analysis_mode='multi',audio=SimpleUploadedFile('broken.wav',b'invalid audio',content_type='audio/wav')))
    assert response.status_code==200 and response.context['error']
    report.update(uploads=uploads,both_models_request='passed',centre_request='passed',invalid_audio_request='handled without server error',
        status='passed',completed_utc=datetime.now(timezone.utc).isoformat())
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:report[k] for k in ['status','python_executable','versions','uploads']},indent=2))

if __name__=='__main__':main()
