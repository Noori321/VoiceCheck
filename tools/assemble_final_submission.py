"""Assemble an explicit allowlist of code, models, documents and research evidence."""
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/final_20261210'
PACKAGE=OUT/'VoiceCheck_Final_Submission'
APP=PACKAGE/'application'
APP.mkdir(parents=True,exist_ok=True)

def copy(source,target):
    target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
def tree(source,target):
    for path in source.rglob('*'):
        if path.is_file() and '__pycache__' not in path.parts and path.suffix not in {'.pyc','.pyo'}:
            copy(path,target/path.relative_to(source))

def assemble():
    for name in ['voice_detection','detector','webapp','tests']:tree(ROOT/name,APP/name)
    for name in ['manage.py','project.py','setup_demo.py','run_demo.py','Start_Demo.cmd',
                 'requirements-release.txt','requirements.txt','requirements-gpu.txt','Dockerfile','.dockerignore']:
        copy(ROOT/name,APP/name)
    lock=OUT/'requirements-lock-windows-py312.txt'
    if lock.exists():copy(lock,APP/lock.name)
    for name in ['prepare_external_evaluation.py','audit_external_evaluation.py','lock_external_protocol.py',
                 'analyze_external_study.py','analyze_window_study.py','analyze_window_pilot.py',
                 'analyze_website_policy.py','plot_window_study.py','verify_release.py','download_xmad.py']:
        copy(ROOT/'tools'/name,APP/'tools'/name)
    run='artifacts/runs/20261205_101420_772501'
    for name in ['checkpoints','reports']:tree(ROOT/run/name,APP/run/name)
    for name in ['experiment.json','environment.txt']:copy(ROOT/run/name,APP/run/name)
    tree(ROOT/'artifacts/xmad_en/manifests',APP/'artifacts/xmad_en/manifests')
    tree(ROOT/'artifacts/research',APP/'artifacts/research')
    tree(ROOT/'artifacts/external_itw_20261210',APP/'artifacts/external_itw_20261210')
    # No raw training or external audio is traversed by this allowlist.
    tree(ROOT/'output/submission/demo_samples',APP/'demo_samples')
    for path in (ROOT/'output/submission/evidence').glob('*'):
        if path.name=='final_metrics.csv' or path.name.endswith('_metrics.json'):
            copy(path,APP/'output/submission/evidence'/path.name)
    docs=PACKAGE/'documents';docs.mkdir(exist_ok=True)
    for name in ['VoiceCheck_Research_Manuscript.docx','VoiceCheck_Final_Course_Report.docx',
                 'VoiceCheck_Presentation_and_Viva_Guide.docx','VoiceCheck_Final_Presentation.html',
                 'VoiceCheck_Final_Presentation.pdf']:
        copy(OUT/name,docs/name)
    lit=PACKAGE/'literature_review'
    for name in ['VoiceCheck_Literature_Review_and_Research_Gap.docx','papers_catalog.json','download_index.csv']:
        source=ROOT/'output/literature_review'/name
        if source.exists():copy(source,lit/name)
    tree(ROOT/'output/literature_review/papers',lit/'papers')
    (APP/'README.txt').write_text('''VoiceCheck final research prototype

Python 3.12, Windows x64 or another platform with compatible PyTorch CPU wheels.
First setup requires internet. No dataset download or training is required for the web demo.

1. Open a terminal in this application folder.
2. py -3.12 setup_demo.py
3. Double-click Start_Demo.cmd, or run:
   .\\.venv-release\\Scripts\\python.exe run_demo.py
4. Open http://127.0.0.1:8000/ and keep the server window open.

The bundled checkpoint files are under artifacts/runs/20261205_101420_772501/checkpoints.
The launcher sets the checkpoint directory explicitly. Uploaded data are not training data.
Use demo_samples for the presentation; its CSV gives dataset truth and original centre predictions.
Those four samples were selected deterministically, not to hide incorrect predictions.

Offline slide deck: ../documents/VoiceCheck_Final_Presentation.html
Arrow keys select slides, Escape shows all slides, N shows presenter notes. PDF copy also supplied.

The independent external study found poor generalisation: Wav2Vec2 accuracy 55.6% centre,
55.8% window mean. These are model scores for research, not proof of authenticity.
See the manuscript for precision, recall, F1, AUC, errors, coverage, latency and uncertainty.

Tests:
.\\.venv-release\\Scripts\\python.exe manage.py test detector
.\\.venv-release\\Scripts\\python.exe -m unittest tests.test_window_analysis tests.test_window_research tests.test_xmad
.\\.venv-release\\Scripts\\python.exe -m tools.verify_release --output verification.json

Training/evaluation reproduction commands are in ../REPRODUCE.txt.
Docker is optional and unverified where Docker is unavailable. Tested deployment is local Django.
''',encoding='utf-8')
    (PACKAGE/'START_HERE_FA.txt').write_text('''بستهٔ نهایی پروژهٔ VoiceCheck
محصل: Mesbahuddin Noori — شماره: T01000692
استاد: Abdulmalik Mohammed

۱. فایل‌های قابل تحویل در پوشهٔ documents هستند:
VoiceCheck_Final_Course_Report.docx: گزارش نهایی برای استاد.
VoiceCheck_Research_Manuscript.docx: متن مقاله با ۱۵ منبع و نتایج واقعی.
VoiceCheck_Final_Presentation.pdf: اسلایدهای ارائه.
VoiceCheck_Final_Presentation.html: اسلایدهای آفلاین قابل بازشدن در مرورگر.
VoiceCheck_Presentation_and_Viva_Guide.docx: متن ارائه، زمان‌بندی و سوال‌های احتمالی استاد.

۲. اجرای سایت:
در پوشهٔ application ترمینال را باز کن. برای نصب نخستین، اینترنت لازم است:
py -3.12 setup_demo.py
بعد روی Start_Demo.cmd دوبار کلیک کن و آدرس زیر را باز کن:
http://127.0.0.1:8000/
پنجرهٔ سرور را باز نگه دار. برای توقف Ctrl+C بزن.
برای اجرای سایت لازم نیست دیتاست را دانلود کنی یا مدل را دوباره آموزش بدهی.

۳. برای ارائه:
از application/demo_samples نمونه‌های واقعی، جعلی و ارجاع‌شده برای بررسی را نشان بده.
برچسب اصلی دیتاست با پیش‌بینی مدل فرق دارد؛ اگر مدل اشتباه کرد، اشتباه را توضیح بده.
در اسلاید HTML با کلیدهای جهت حرکت کن، با Escape همه را ببین و با N یادداشت‌ها را نمایش بده.

۴. یافتهٔ مهم:
در آزمایش مستقل روی ۱۰۰۰ فایل انگلیسی، دقت Wav2Vec2 از ۵۵٫۶٪ به ۵۵٫۸٪ رسید.
برتری قطعی چندبخشی ثابت نشد و قاعدهٔ پایداری از کنترل ساده بهتر نبود.
مقاله این نتیجه را صادقانه گزارش می‌کند. درصد امتیاز مدل، اطمینان درست‌بودن پاسخ نیست.

۵. کد، وزن مدل‌ها، روش ثبت‌شده، نتایج هر فایل و بررسی هم‌پوشانی در application/artifacts هستند.
مرور مقالات و PDF منابع در literature_review هستند.
صداهای خام دیتاست مستقل و دیتاست کامل آموزش در این بسته بازنشر نشده‌اند.

کار فنی و مواد تحویل آماده‌اند. ارائهٔ حضوری، بازبینی و تأیید نهایی نویسنده،
و ارسال به استاد یا ژورنال اقدام شخصی تو است. این بسته به کسی ارسال نشده و پذیرش مقاله تضمین نشده است.
''',encoding='utf-8')
    (PACKAGE/'REPRODUCE.txt').write_text('''Reproducing experiments (run commands from application)

The saved predictions reproduce the reported metrics without retraining. Model and dataset
hashes, the external overlap audit and local protocol timestamps are retained in artifacts.
The original study used one training seed. A later replay is reproduction, not a new untouched test.

Software validation:
python -m tools.verify_release --output verification.json

Recreate English XMAD manifests after obtaining the original en.zip from the source repository:
python -m voice_detection.xmad --archive PATH_TO_EN_ZIP --root dataset/raw/XMAD-Bench --output artifacts/xmad_en/manifests

Retrain into NEW folders; do not overwrite supplied checkpoints:
python -m voice_detection.pipeline train --model cnn --manifests artifacts/xmad_en/manifests --output artifacts/new_training --epochs 20 --patience 5 --batch-size 8 --seed 42
python -m voice_detection.pipeline train --model transfer --manifests artifacts/xmad_en/manifests --output artifacts/new_training --epochs 20 --patience 5 --batch-size 2 --seed 42

On a CPU this can take much longer than GPU training. Pretrained backbone download is required
for first transfer training, but never for loading the bundled final checkpoint for inference.

External audio is not shipped. Reacquire the exact pinned 1000-file release:
python tools/prepare_external_evaluation.py download
python -m tools.audit_external_evaluation
python -m voice_detection.window_research --manifest artifacts/external_itw_20261210/evaluation.csv --external-protocol artifacts/external_itw_20261210/locked_protocol.json --output artifacts/external_reproduction_new
python -m tools.analyze_external_study --input artifacts/external_reproduction_new
python -m tools.analyze_website_policy --input artifacts/external_reproduction_new
python -m tools.plot_window_study --input artifacts/external_reproduction_new

The audit rebuilds local audio paths and checks external crops against supplied XMAD hashes.
It does not verify real-world speaker identity separation or backbone pretraining contamination.
Use a fresh output folder for each replay. Never tune a threshold on the external labels.

Original XMAD test reports were inspected before the window study. Development data selected
the checkpoints. The separate In-the-Wild subset was acquired and scored after the local
external protocol lock, with no additional model fitting.

Original dataset: https://huggingface.co/datasets/unibuc-cs/XMAD-Bench
External revision: https://huggingface.co/datasets/modulate/svd-eval-in-the-wild/tree/07b416f19f8f69a9ce05f8d43d0420d2c1f4bc22
''',encoding='utf-8')
    (PACKAGE/'DATA_AND_MODEL_NOTICES.txt').write_text('''Data and model notices

No full XMAD training corpus or external evaluation audio is redistributed in this bundle.
The four existing XMAD demonstration clips are for the private academic demonstration and
retain source IDs and dataset labels in their accompanying CSV. Consult the upstream data
terms before any onward distribution. This bundle is not a new licence grant for data.

External subset: Modulate SVD Eval In-the-Wild, pinned revision in locked_protocol.json.
The subset card states CC BY-SA 4.0. The original Fraunhofer dataset page states CC BY-NC 4.0.
This discrepancy is recorded rather than resolved by assertion; retrieve audio from upstream
and check applicable terms. Audio from that external set is intentionally excluded here.

The Wav2Vec2 BASE representation is pretrained third-party model technology; the supplied
checkpoint contains that backbone and the project-trained head. PyTorch and torchaudio
remain third-party dependencies with their own notices. This is not a new claim of ownership
of those upstream models or source datasets.

The downloaded research papers retain their original authorship and publication notices.
They are included as the user's previously acquired research references, not republished articles.
''',encoding='utf-8')
    print(PACKAGE)

def finalize():
    verification=OUT/'release_verification.json'
    if not verification.exists() or json.loads(verification.read_text())['status']!='passed':
        raise ValueError('Isolated release verification must pass before final packaging.')
    copy(verification,PACKAGE/'release_verification.json')
    def deliverable(path):
        return path.is_file() and not any(part in {'__pycache__','.cache','.venv','.venv-release','.venv-gpu'} for part in path.relative_to(PACKAGE).parts) and path.suffix not in {'.pyc','.pyo'}
    checks=[]
    for path in sorted(PACKAGE.rglob('*')):
        if deliverable(path) and path.name!='SHA256SUMS.txt':
            checks.append(hashlib.sha256(path.read_bytes()).hexdigest()+'  '+path.relative_to(PACKAGE).as_posix())
    (PACKAGE/'SHA256SUMS.txt').write_text('\n'.join(checks)+'\n',encoding='utf-8')
    dest=OUT/'VoiceCheck_Final_Submission.zip'
    with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for path in sorted(PACKAGE.rglob('*')):
            if deliverable(path):z.write(path,path.relative_to(OUT))
    with zipfile.ZipFile(dest) as z:
        broken=z.testzip()
        if broken:raise ValueError('Archive CRC failed: '+broken)
    print('Archive',dest,'bytes',dest.stat().st_size,'files',len(checks)+1)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--finalize',action='store_true');args=p.parse_args()
    assemble()
    if args.finalize:finalize()
