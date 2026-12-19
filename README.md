# AI-Generated Voice Detection Using Deep Learning

This project compares a **CNN trained from scratch** with **transfer learning using pretrained Wav2Vec2 Base** and provides a **Django speech upload application**.

## Final submission and independent evaluation (10 December 2026)

The completed materials are in `output/final_20261210`: the research manuscript, final lecturer report, 14-slide PDF and offline HTML presentation, viva guide, isolated CPU verification, and the complete submission ZIP. Read `VoiceCheck_Final_Submission/START_HERE_FA.txt` first.

The fixed models were evaluated on the entire published 1,000-clip English Modulate In-the-Wild subset, after a local protocol lock and exact-input overlap audit. Wav2Vec2 accuracy was **55.6% for the centre window and 55.8% for the unique-window mean**; the speaker-cluster interval includes zero improvement. Stability review did not beat simple score-margin controls. These adverse results are retained in the paper and evidence; the prototype does not establish reliable authentication of unfamiliar audio.

For this computer, double-click `Start_Demo.cmd` or run `.\.venv-release\Scripts\python.exe run_demo.py`, then open http://127.0.0.1:8000/. The isolated CPU environment passed 26 Django tests and 12 research/preparation tests, plus real-checkpoint upload requests. For a new computer, run `py -3.12 setup_demo.py` first; no data download or retraining is needed for the web demo.

## Current website: multi-window research mode

The website defaults to **Wav2Vec2** and **Start, center and end**. Each crop uses the checkpoint's input duration (4 seconds for the completed English run). It shows each window's score, the mean across distinct valid windows, and the original center-only baseline on the same upload. Identical crops count once. Silent crops are shown as unavailable; an entirely silent upload is rejected.

The **Human review needed** message is experimental guidance: fewer than two distinct valid windows, a silent crop, disagreeing labels, or a Fake-score range greater than 20 percentage points triggers review. The existing 40-60% mean-score display band also triggers review. These rules do not provide calibrated confidence or demonstrate a performance improvement. Long uploads are sampled at three positions, not analyzed continuously. The center-only mode and optional CNN comparison remain available.

To open the completed English experiment:

```powershell
$env:VOICE_CHECKPOINT_DIR = 'artifacts/runs/20261205_101420_772501/checkpoints'
.\.venv-gpu\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Open http://127.0.0.1:8000/. Restart an older `--noreload` server to load the new Python code. Without an explicit environment override, Django uses the completed English checkpoint folder when present, then falls back to `artifacts/checkpoints`. The `project.py run/demo` helpers still set their own explicit older paths.

## XMAD-Bench English workflow

The English dataset uses a separate preparation path. See [XMAD_ENGLISH_GUIDE.txt](XMAD_ENGLISH_GUIDE.txt) for the exact split policy and audit files.

```powershell
# Extract and audit every English recording; create compatible manifests:
.\.venv\Scripts\python.exe -u -m voice_detection.xmad

# After artifacts/xmad_en/manifests/summary.json reports ready=true:
.\.venv-gpu\Scripts\python.exe train_gpu.py --manifests artifacts/xmad_en/manifests --epochs 20 --evaluate
```

This workflow uses speaker-separated training/development data derived from the official training split. The released CommonVoice `val` partition remains the **in-domain test**, and M-AILABS remains the **cross-domain test**. `eval.csv` aliases `test_ood.csv`; they are the same data. Results are saved separately under each new run's `reports/in_domain` and `reports/cross_domain` folders. This is an **English-only** experiment. Previous ASVspoof datasets, checkpoints and reports remain separate.

The ASVspoof results and original commands below describe the earlier workflow.

**Current verification:** all 121,461 protocol-listed audio files were found; both models were trained for one epoch on 16 training recordings and validated on 16 development recordings; both were evaluated on 16 held-out evaluation recordings. Reports are in `artifacts/smoke/reports`. All 16 automated tests passed, including comparison-mode upload rewind and score interpretation. Actual FLAC uploads were previously verified through HTTP for both models. Browser visual verification was unavailable. **Full-dataset training and final research evaluation have not been run.**

For simple instructions, open **[HOW_TO_USE.txt](HOW_TO_USE.txt)**. The shortcut commands, from this project folder, are:

### GPU training on this laptop

Use `.venv-gpu` for the RTX 3050; `.venv` is CPU only. The GPU launcher uses separate batch sizes (CNN 8, Wav2Vec2 2), keeps each experiment in a new `artifacts/runs/<timestamp>` directory, and writes progress to that directory's `training.log`.

Verified on November 15, 2026: missing GPU-environment dependencies were installed from locally cached wheels; `pip check` and all 16 project tests passed. Both models completed a one-epoch, 16-recording CUDA training/validation/evaluation workflow in `artifacts/runs/20261115_100801_482325`. All 121,461 manifest paths and labels were checked against the official protocols, with no missing paths, duplicate recording IDs, or overlap in speakers/recording IDs across splits. A balanced sample of 64 recordings per split decoded and preprocessed successfully; every audio file has not been decoded during this audit. Full training is still pending.

The 128-recording GPU benchmark in `artifacts/benchmarks/20261115_100840_505233/benchmark.json` estimates about 63 minutes for 20 CNN epochs, 29 minutes for transfer feature extraction plus 20 head-training epochs, and 39 minutes for both full evaluations: roughly 2 hours 10 minutes total. Allow 3 hours or more for disk access and sustained laptop performance; this short warm-cache extrapolation is not a completion guarantee. Early stopping may shorten training. Training/evaluation need no internet once dependencies and pretrained weights are present, as they are now. Keep the laptop plugged in, ventilated, and awake.

```powershell
# Both models on the complete official training/development splits, then final evaluation:
.\.venv-gpu\Scripts\python.exe train_gpu.py --epochs 20 --evaluate

# Short speed estimate without saving trained models or using evaluation recordings:
.\.venv-gpu\Scripts\python.exe -m voice_detection.benchmark --samples 128
```

Twenty epochs is a maximum; each model stops after five epochs without improved development macro F1. `--epochs 5` gives a shorter initial experiment using all training data, but may stop before convergence. Full evaluation processes 71,237 recordings per model and needs additional time. Checkpoints are saved when development F1 improves; optimizer state and transfer embeddings are not saved, so interrupted runs cannot resume exactly.

To serve a GPU launcher's completed experiment, use its actual checkpoint directory (the `project.py run` shortcut uses a different directory):

```powershell
$env:VOICE_CHECKPOINT_DIR = 'artifacts/runs/<timestamp>/checkpoints'
.\.venv-gpu\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

### Original commands

```powershell
# Open the website with existing demo checkpoints:
.\.venv\Scripts\python.exe project.py demo

# After stopping the demo with Ctrl+C, train both on the full dataset:
.\.venv\Scripts\python.exe project.py train

# After training finishes, generate the final comparison:
.\.venv\Scripts\python.exe project.py evaluate

# Open the website using full-training checkpoints:
.\.venv\Scripts\python.exe project.py run
```

The website now defaults to **Compare both models**. It rewinds the same upload before each prediction, shows the recording's name, and explains agreement or disagreement. Demo results are marked **no reliable verdict**. For full checkpoints, fake scores from 40% to 60% receive an **Inconclusive** display label; this is an explicit review heuristic, not calibrated uncertainty. Raw classifier labels and research metrics still use threshold 0.5, so this UI guidance does not change reported precision, recall or F1. Scores from different classifiers are not averaged into an ensemble prediction.

For example, CNN score 49.28% and Wav2Vec2 score 56.26% produce different raw labels on the same file because they straddle 50%. Demo training on 16 recordings does not establish which label is correct. Wav2Vec2 is a pretrained speech feature extractor with a newly trained classification head, not a pretrained detector of generated voices. Full training/evaluation are needed to compare detection performance.

To create two real and two fake upload examples with official dataset labels, run `.\.venv\Scripts\python.exe project.py samples` and open `artifacts/examples`. These four files are for learning the interface, not estimating accuracy.

## 1. Dataset and labels

Your downloaded dataset is ASVspoof 2019 Logical Access at `dataset/raw/LA`.

| Official split | Real (bonafide) | Fake (spoof) | Purpose |
| --- | ---: | ---: | --- |
| train | 2,580 | 22,800 | Fit model parameters |
| dev | 2,548 | 22,296 | Select best checkpoint using macro F1 |
| eval | 7,355 | 63,882 | Final held-out comparison |

Class **0 = real**, class **1 = fake**. Labels come from the official **CM protocols**, not the ASV speaker verification protocols. Do not randomly mix these splits: the evaluation attacks include systems absent from training. Keep evaluation data out of training and model selection.

## 2. Environment (PowerShell)

Open a terminal in this project directory. Your existing `.venv` contains PyTorch and the audio libraries; Django is also required.

```powershell
# Only if creating a fresh environment:
py -3.12 -m venv .venv

# Install project requirements:
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

PyTorch and torchaudio should use matching release versions and the same CPU/CUDA build. The existing environment imports both successfully; it currently reports **CPU only**. For a new environment, use the matching installation command from https://pytorch.org/get-started/locally/ rather than mixing wheels. A GPU is strongly recommended for full experiments.

Commands below call the virtual environment directly, so PowerShell activation is optional.

## 3. Validate the dataset

```powershell
.\.venv\Scripts\python.exe -m voice_detection.pipeline prepare
```

This checks every protocol-listed audio path and creates `artifacts/manifests/train.csv`, `dev.csv`, `eval.csv`, and `summary.json`. These manifests contain absolute paths; regenerate them if you move the project.

## 4. Train both approaches

First verify the complete workflow with a tiny subset:

```powershell
.\.venv\Scripts\python.exe -m voice_detection.pipeline train --model cnn --limit 16 --epochs 1 --batch-size 4 --output artifacts/smoke/checkpoints
.\.venv\Scripts\python.exe -m voice_detection.pipeline train --model transfer --limit 16 --epochs 1 --batch-size 2 --output artifacts/smoke/checkpoints
```

The first transfer run downloads about **360 MB** of pretrained weights from PyTorch into `.cache/torch/checkpoints`. Downloading requires internet access. Subsequent runs reuse those weights. A transfer checkpoint includes the backbone, so serving it does not download anything.

**Tiny-subset results only verify the software. They are not research results and should not be used to claim detection accuracy.** The app displays a warning for subset-trained checkpoints.

For your actual experiment, run these commands with **no `--limit`**:

```powershell
.\.venv\Scripts\python.exe -m voice_detection.pipeline train --model cnn --epochs 20 --batch-size 8
.\.venv\Scripts\python.exe -m voice_detection.pipeline train --model transfer --epochs 20 --batch-size 8
```

Both use seed 42, 4 seconds of audio, AdamW, weighted cross entropy, and development macro F1 checkpoint selection. Training stops after five epochs without improvement. CPU runs can take many hours; the transfer model extracts all training/development embeddings once per run, then trains the small head on those embeddings in memory. Lower `--batch-size` if memory is limited. Use `--device cuda` only with a working CUDA PyTorch installation.

**CNN:** 16 kHz mono audio → log mel spectrogram (64 mel bands) → three convolution/batch normalization/ReLU/pooling blocks → global pooling → two-class classifier.

**Transfer:** 16 kHz mono audio → frozen pretrained `torchaudio.pipelines.WAV2VEC2_BASE` → final-layer temporal mean/std pooling → trainable classification head. This is feature-extraction transfer learning; the pretrained backbone remains frozen. It was pretrained for speech representation learning, so the head still needs your real/fake labels.

Both center crop recordings longer than four seconds and repeat shorter recordings. CNN mel standardization is per recording. No statistics are fitted to development or evaluation data. This is a comparison of two complete approaches, not an experiment isolating pretraining alone.

Full-training checkpoints are saved as:

```text
artifacts/checkpoints/cnn.pt
artifacts/checkpoints/transfer.pt
```

Epoch histories are saved alongside them. Re-running the same model/output overwrites its previous checkpoint; choose a different `--output` directory to preserve an experiment.

## 5. Evaluate and compare

For the small workflow test:

```powershell
.\.venv\Scripts\python.exe -m voice_detection.pipeline evaluate --checkpoints artifacts/smoke/checkpoints/cnn.pt artifacts/smoke/checkpoints/transfer.pt --limit 16 --output artifacts/smoke/reports
```

For final results, after full training:

```powershell
.\.venv\Scripts\python.exe -m voice_detection.pipeline evaluate --checkpoints artifacts/checkpoints/cnn.pt artifacts/checkpoints/transfer.pt
```

Outputs in `artifacts/reports`:

| File | Contains |
| --- | --- |
| `comparison.csv` | Side-by-side accuracy, precision, recall, F1, macro F1, inference latency |
| `cnn_metrics.json`, `transfer_metrics.json` | Full metrics, per-class report, timing settings and subset provenance |
| `*_confusion_matrix.png` | Confusion matrix images |
| `*_predictions.csv` | Recording ID, attack, true/predicted labels, fake probability, latency |

Precision, recall and F1 in the comparison use **fake as the positive class** at threshold 0.5. Macro F1 gives equal importance to the two classes; inspect it and both per-class recalls because the dataset is imbalanced. Confusion matrix rows are actual labels and columns predicted labels, in `[real, fake]` order: `[[real→real, real→fake], [fake→real, fake→fake]]`.

Inference time is measured at batch size one after three warm-up passes, on the same device and thread count for both models. It includes file decoding, preprocessing, model execution and retrieving the prediction. It excludes checkpoint loading, web/network upload, and warm-up. Mean, median and p95 milliseconds are recorded. GPU timing synchronizes CUDA. Different machines and file-cache conditions can change latency; repeat measurements for formal benchmarking. `--threads 4` is the default global option and must precede the subcommand if changed.

For your report, fill the comparison table from the **full** evaluation output. Do not assume transfer learning wins: unseen attacks can reduce performance. Consider repeated training seeds and uncertainty estimates for a stronger study; this implementation provides a reproducible single-seed baseline, not confidence intervals.

## 6. Run the Django app

After full training:

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

To try the app with the small test checkpoints instead:

```powershell
$env:VOICE_CHECKPOINT_DIR = 'artifacts/smoke/checkpoints'
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Open **http://127.0.0.1:8000/**. Select a model, upload a speech recording, and click **Analyze voice**. The app displays real/fake, an uncalibrated fake model score, and processing time. It accepts WAV, FLAC and OGG up to 10 MB and 60 seconds. It checks decoding and silence, processes a fixed center window, and does not save uploaded recordings as application files. Django may spool uploads to temporary files during requests. MP3 is intentionally excluded to avoid codec-dependent behavior.

Clear the smoke override before serving fully trained models:

```powershell
Remove-Item Env:VOICE_CHECKPOINT_DIR -ErrorAction SilentlyContinue
```

The first prediction includes cold initialization overhead, while reported comparison latency uses warm models. Scores are not calibrated certainty and do not establish that a recording is authentic. ASVspoof performance may not generalize to new generators, languages or microphones.

This is a local research server. Before public deployment, use a production WSGI server, set `DJANGO_DEBUG=0`, set a private `DJANGO_SECRET_KEY`, configure `DJANGO_ALLOWED_HOSTS`, enforce request limits at the proxy, and plan for model memory/CPU consumption. No database or migrations are required for this app.

## 7. Run verification

```powershell
.\.venv\Scripts\python.exe manage.py test detector
```

Tests cover audio resampling, duration/silence validation, CNN checkpoint parity, valid uploads, invalid uploads, missing checkpoints, model choice validation, and CSRF enforcement. The separate smoke commands verify training and held-out evaluation with real dataset recordings.

## Source layout

`voice_detection/audio.py` holds shared preprocessing; `data.py` reads official protocols; `models.py` defines both networks; `pipeline.py` trains and evaluates. `detector/` contains the upload form, inference service, view and template. `webapp/` holds Django configuration.

References: [PyTorch Wav2Vec2 feature extraction](https://docs.pytorch.org/audio/2.3.0/generated/torchaudio.models.Wav2Vec2Model.html), [pretrained bundle definitions](https://github.com/pytorch/audio/blob/main/src/torchaudio/pipelines/_wav2vec2/impl.py), [Django file uploads](https://docs.djangoproject.com/en/5.2/topics/http/file-uploads/). Dataset structure and labels were verified against your local `dataset/raw/LA/README.LA.txt`. Retain its license and attribution when using or redistributing dataset material.
