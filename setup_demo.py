"""Create a compatible local CPU environment, without downloading data or training."""
from pathlib import Path
import argparse
import os
import subprocess
import sys
import venv

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--environment', default='.venv-release')
    args=p.parse_args()
    root=Path(__file__).resolve().parent
    if sys.version_info[:2] != (3,12):
        raise SystemExit('Use Python 3.12: py -3.12 setup_demo.py')
    environment=root/args.environment
    python=environment/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    if not python.exists(): venv.EnvBuilder(with_pip=True).create(environment)
    subprocess.run([str(python),'-m','pip','install','torch==2.7.1','torchaudio==2.7.1',
                    '--index-url','https://download.pytorch.org/whl/cpu'],check=True,cwd=root)
    subprocess.run([str(python),'-m','pip','install','-r','requirements-release.txt'],check=True,cwd=root)
    subprocess.run([str(python),'-m','pip','check'],check=True,cwd=root)
    print('Ready. Run: '+str(python)+' run_demo.py')

if __name__=='__main__': main()
