"""Start the local Django demo with explicitly checked saved model paths."""
import os
from pathlib import Path
import subprocess
import sys

def main():
    root=Path(__file__).resolve().parent
    candidates=[root/'models',root/'artifacts/runs/20261205_101420_772501/checkpoints']
    folder=Path(os.environ['VOICE_CHECKPOINT_DIR']) if os.environ.get('VOICE_CHECKPOINT_DIR') else next(
        (p for p in candidates if (p/'transfer.pt').is_file() and (p/'cnn.pt').is_file()),candidates[0])
    if not all((folder/f'{model}.pt').is_file() for model in ['transfer','cnn']):
        raise SystemExit('Saved models are missing. Keep the models folder beside run_demo.py.')
    env=os.environ.copy();env['VOICE_CHECKPOINT_DIR']=str(folder.resolve())
    print('Open http://127.0.0.1:8000/ . Keep this window open. Ctrl+C stops the demo.',flush=True)
    return subprocess.call([sys.executable,'manage.py','runserver','127.0.0.1:8000','--noreload'],cwd=root,env=env)

if __name__=='__main__': raise SystemExit(main())
