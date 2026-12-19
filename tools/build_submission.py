"""Create the course submission materials from saved full-test predictions.

No model fitting or threshold tuning takes place here. Original run reports remain unchanged.
"""
from pathlib import Path
from xml.sax.saxutils import escape
import csv
import json
import hashlib
import shutil
import html
import zipfile
import os
os.environ.setdefault('MPLCONFIGDIR', str(Path(__file__).resolve().parents[1] / '.cache/matplotlib'))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import roc_auc_score, roc_curve, accuracy_score, f1_score, confusion_matrix
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer, PageBreak, Image, Preformatted

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'artifacts/runs/20261205_101420_772501'
OUT = ROOT / 'output/submission'
FIG = OUT / 'figures'
for folder in [OUT, FIG, OUT/'demo_samples', OUT/'evidence']:
    folder.mkdir(parents=True, exist_ok=True)
NAME = 'Mesbahuddin Noori'
SID = 'T01000692'
LECTURER = 'Abdulmalik Mohammed'
DATE = '7 December 2026'
TITLE = 'AI-Generated Voice Detection Using Deep Learning'
refs = [
 ('Ciobanu et al. (2026). XMAD-Bench: Cross-Domain Multilingual Audio Deepfake Benchmark. Findings of EACL, pp. 3109-3120.', 'https://aclanthology.org/2026.findings-eacl.162/'),
 ('Baevski, Zhou, Mohamed and Auli (2020). wav2vec 2.0: A Framework for Self-Supervised Learning of Speech Representations. arXiv:2006.11477.', 'https://arxiv.org/abs/2006.11477'),
 ('Jung et al. (2021). AASIST: Audio Anti-Spoofing using Integrated Spectro-Temporal Graph Attention Networks. arXiv:2110.01200.', 'https://arxiv.org/abs/2110.01200'),
 ('University of Bucharest. XMAD-Bench dataset card and generation documentation. Accessed 7 December 2026.', 'https://huggingface.co/datasets/unibuc-cs/XMAD-Bench'),
 ('Torchaudio 2.7. WAV2VEC2_BASE bundle documentation. Accessed 7 December 2026.', 'https://docs.pytorch.org/audio/2.7.0/generated/torchaudio.pipelines.WAV2VEC2_BASE.html'),
 ('Docker. Dockerfile reference. Accessed 7 December 2026.', 'https://docs.docker.com/reference/dockerfile/'),
]

# Recompute threshold metrics as a consistency check, then supplement with AUC.
allrows = {}
metrics = []
for domain in ['in_domain', 'cross_domain']:
    for model in ['cnn', 'transfer']:
        original = RUN/'reports'/domain
        with (original/f'{model}_predictions.csv').open(newline='') as f:
            rows = list(csv.DictReader(f))
        allrows[(domain,model)] = rows
        y=np.array([int(r['label']) for r in rows]); pred=np.array([int(r['prediction']) for r in rows])
        score=np.array([float(r['fake_probability']) for r in rows])
        saved=json.loads((original/f'{model}_metrics.json').read_text())
        assert np.isfinite(score).all() and ((score>=0)&(score<=1)).all()
        assert np.array_equal(pred,(score>=0.5).astype(int))
        assert abs(accuracy_score(y,pred)-saved['accuracy'])<1e-12
        assert abs(f1_score(y,pred)-saved['f1'])<1e-12
        assert confusion_matrix(y,pred).tolist()==saved['confusion_matrix']
        saved.update(domain=domain,roc_auc=float(roc_auc_score(y,score)),
                     provenance='AUC recomputed from original saved probabilities; threshold=0.5 unchanged.')
        (OUT/'evidence'/f'{domain}_{model}_metrics.json').write_text(json.dumps(saved,indent=2))
        metrics.append(saved)
        fig,ax=plt.subplots(figsize=(4.6,3.8))
        ax.imshow(saved['confusion_matrix'],cmap='Blues')
        for i in range(2):
            for j in range(2):
                v=saved['confusion_matrix'][i][j]
                ax.text(j,i,f'{v:,}',ha='center',va='center',fontsize=15,color='white' if v>np.max(saved['confusion_matrix'])/2 else '#16354b')
        ax.set(xticks=[0,1],yticks=[0,1],xticklabels=['Real','Fake'],yticklabels=['Real','Fake'],xlabel='Predicted label',ylabel='Actual label',title=f"{'CNN' if model=='cnn' else 'Wav2Vec2'} / {domain.replace('_',' ')}")
        fig.tight_layout();fig.savefig(FIG/f'{domain}_{model}_confusion.png',dpi=160);plt.close(fig)

fields=['domain','model','samples','accuracy','precision','recall','f1','macro_f1','roc_auc','mean_inference_ms','p95_inference_ms']
with (OUT/'evidence/final_metrics.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(metrics)

fig,axes=plt.subplots(1,2,figsize=(10,4.2))
for ax,domain in zip(axes,['in_domain','cross_domain']):
    for model,color in [('cnn','#146858'),('transfer','#cb7643')]:
        rows=allrows[(domain,model)]
        y=[int(r['label']) for r in rows];s=[float(r['fake_probability']) for r in rows]
        x,t,_=roc_curve(y,s)
        ax.plot(x,t,color=color,label=f"{'CNN' if model=='cnn' else 'Wav2Vec2'} AUC={roc_auc_score(y,s):.4f}")
    ax.plot([0,1],[0,1],'--',color='#999999',linewidth=1)
    ax.set(title=f"{domain.replace('_',' ').capitalize()} ROC",xlabel='False positive rate',ylabel='True positive rate',xlim=(0,1),ylim=(0,1.02))
    ax.legend(loc='lower right',fontsize=8);ax.grid(alpha=.15)
fig.tight_layout();fig.savefig(FIG/'roc_curves.png',dpi=180);plt.close(fig)
fig,ax=plt.subplots(figsize=(8.6,3.7))
x=np.arange(2)
for i,(model,col) in enumerate([('cnn','#146858'),('transfer','#cb7643')]):
    values=[100*next(m['accuracy'] for m in metrics if m['domain']==d and m['model']==model) for d in ['in_domain','cross_domain']]
    bars=ax.bar(x+(i-.5)*.32,values,.32,label='CNN' if model=='cnn' else 'Wav2Vec2',color=col)
    ax.bar_label(bars,fmt='%.2f%%',padding=3,fontsize=10)
ax.set(xticks=x,xticklabels=['In-domain (21,368)','Cross-domain (39,690)'],ylabel='Accuracy (%)',ylim=(0,112))
ax.legend(loc='upper right',frameon=False);ax.spines[['top','right']].set_visible(False)
fig.tight_layout();fig.savefig(FIG/'accuracy.png',dpi=180);plt.close(fig)

# Demonstration samples selected by label and sorted ID, never by correctness.
samples=[]
for domain,manifest in [('in_domain','test_id.csv'),('cross_domain','test_ood.csv')]:
    with (ROOT/'artifacts/xmad_en/manifests'/manifest).open(newline='',encoding='utf-8') as f:
        source=list(csv.DictReader(f))
    for label in [0,1]:
        r=min((r for r in source if int(r['label'])==label),key=lambda r:r['id'])
        name=f"{domain}_{'real' if label==0 else 'fake'}.wav"
        shutil.copyfile(r['path'],OUT/'demo_samples'/name)
        sample=dict(filename=name,domain=domain,dataset_label='Real' if label==0 else 'Fake',id=r['id'])
        for model in ['cnn','transfer']:
            match=next(row for row in allrows[(domain,model)] if row['id']==r['id'])
            sample[f'{model}_prediction']='Fake' if int(match['prediction']) else 'Real'
            sample[f'{model}_fake_score']=float(match['fake_probability'])
        samples.append(sample)
with (OUT/'demo_samples/labels_and_saved_predictions.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(samples[0]));w.writeheader();w.writerows(samples)

S=getSampleStyleSheet()
for name in ['Normal','BodyText']:
    S[name].fontName='Times-Roman';S[name].fontSize=11;S[name].leading=15;S[name].spaceAfter=8
S.add(ParagraphStyle(name='H',fontName='Times-Bold',fontSize=17,leading=22,spaceAfter=12))
S.add(ParagraphStyle(name='Sub',fontName='Times-Bold',fontSize=12,leading=16,spaceBefore=10,spaceAfter=5))
S.add(ParagraphStyle(name='Tiny',fontName='Times-Roman',fontSize=8.5,leading=11))
S['Code'].fontName='Courier';S['Code'].fontSize=7.2;S['Code'].leading=10
S['Code'].spaceBefore=5;S['Code'].spaceAfter=10;S['Code'].backColor=colors.HexColor('#f1f4f6');S['Code'].borderPadding=6
story=[];htmlparts=[]
def p(t):story.append(Paragraph(t,S['Normal']));htmlparts.append(f'<p>{t}</p>')
def sub(t):story.append(Paragraph(t,S['Sub']));htmlparts.append(f'<h3>{t}</h3>')
def page(t):
    if story:story.append(PageBreak())
    story.append(Paragraph(t,S['H']));htmlparts.append(f'<h2>{t}</h2>')
def code(t):story.append(Preformatted(t,S['Code']));htmlparts.append('<pre>'+html.escape(t)+'</pre>')
def table(rows,widths=None):
    widths=widths or [490/len(rows[0])]*len(rows[0])
    data=[[Paragraph(escape(str(c)),S['Tiny']) for c in r] for r in rows]
    t=Table(data,colWidths=widths,repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e6edf1')),('LINEBELOW',(0,0),(-1,-1),.3,colors.HexColor('#bfcbd2')),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
    story.append(t);story.append(Spacer(1,10))
    htmlparts.append('<table>'+''.join('<tr>'+''.join('<td>'+html.escape(str(c))+'</td>' for c in r)+'</tr>' for r in rows)+'</table>')
def image(name,w=490,h=None):
    from PIL import Image as PI
    iw,ih=PI.open(FIG/name).size
    story.append(Image(str(FIG/name),width=w,height=h or w*ih/iw))
    htmlparts.append(f'<img src="figures/{name}" alt="{name}"/>')
def foot(c,d):
    c.setFont('Times-Roman',8);c.setFillColor(colors.HexColor('#556674'))
    c.drawString(48,28,NAME+' - Deep Learning project');c.drawRightString(547,28,str(d.page))
def save_pdf(filename,title):
    SimpleDocTemplate(str(OUT/filename),pagesize=A4,leftMargin=48,rightMargin=48,topMargin=46,bottomMargin=48,title=title,author=NAME).build(story,onFirstPage=foot,onLaterPages=foot)

# Academic report follows the lecturer's university/title-page wording.
story.append(Spacer(1,56))
for text,size in [('Afghan International Islamic University',20),('Department of Artificial Intelligence',17)]:
    story.append(Paragraph(text,ParagraphStyle(name='cover'+str(size),fontName='Times-Roman',fontSize=size,leading=size+7,alignment=1,spaceAfter=20)))
story.append(Spacer(1,45))
story.append(Paragraph(TITLE,ParagraphStyle(name='ct',fontName='Times-Bold',fontSize=24,leading=31,alignment=1)))
story.append(Spacer(1,18))
story.append(Paragraph('A comparison of a spectrogram CNN and frozen Wav2Vec2 transfer learning on English XMAD-Bench',ParagraphStyle(name='cs',fontName='Times-Roman',fontSize=13,leading=18,alignment=1)))
story.append(Spacer(1,38))
for text in ['Submitted by',NAME,'Student ID: '+SID,'Course: Deep Learning','Lecturer: '+LECTURER,'Report prepared: '+DATE,'Submission date: confirm with lecturer']:
    story.append(Paragraph(text,ParagraphStyle(name='meta',fontName='Times-Roman',fontSize=12,leading=20,alignment=1)))

page('Abstract and project objectives')
p('This project develops a local web prototype for detecting AI-generated speech and compares two deep-learning approaches. A log-mel spectrogram CNN learns from scratch, while a frozen pretrained Wav2Vec2 backbone supplies features to a trainable classifier head. The English XMAD-Bench subset supplies 136,058 labelled recordings. Speaker-separated training and development splits contain 69,550 and 5,450 recordings. Held-out tests contain 21,368 in-domain and 39,690 cross-domain recordings. Both models use the same mono 16 kHz, four-second input preprocessing and development macro F1 checkpoint selection.')
p('The CNN achieves 99.94% in-domain accuracy and 52.89% cross-domain accuracy. Wav2Vec2 achieves 96.93% and 68.66%, respectively. Cross-domain ROC AUC is 0.4423 for CNN and 0.7598 for Wav2Vec2. Mean cross-domain CUDA inference time is 11.44 ms for CNN and 32.07 ms for Wav2Vec2. A Django application accepts recordings and compares both outputs. The results demonstrate a completed prototype and a substantial generalization gap, rather than reliable authentication of arbitrary recordings.')
sub('Problem statement and target user')
p('The approved domain is <b>Security</b>. The prototype helps a person reviewing a suspicious speech recording obtain an automated warning and compare model behavior. A lecturer, researcher or security reviewer can inspect the scores and investigate further. False accusations of fake audio can harm genuine speakers, so predictions support human review rather than automatic adverse decisions.')
sub('Objectives')
p('Implement a CNN baseline and a pretrained transfer-learning approach; compare them on fixed held-out data using accuracy, precision, recall, F1, ROC AUC, confusion matrices and latency; and provide a runnable Django upload interface. The central research question asks whether frozen pretrained speech features improve generalization to different recording sources and generation methods.')
sub('Scope')
p('This report describes the completed English experiment only. Earlier ASVspoof experiments remain separate. The work does not measure speaker identity, transcription accuracy, Persian/Dari performance, general multilingual detection or full Wav2Vec2 fine-tuning.')

page('1. Assignment requirements and evidence')
p('The supplied two-page Project_instruction.pdf requests a focused six-week deep-learning prototype. Page 2 supplies the university title-page layout. The following map separates assignment requirements from optional additions.')
table([['Lecturer requirement','Project evidence / state'],['Clear problem and target benefit','Security problem and target reviewer described in this report'],['Documented data','Public real/synthetic English benchmark, provenance, generation labels and fixed split audit'],['Deep-learning model','CNN implemented; pretrained Wav2Vec2 features and trainable head compared'],['Runnable prototype','Local Django upload UI; source, startup script and saved checkpoints'],['Held-out evaluation','Two full tests; metrics, confusion matrices, ROC AUC and latency'],['Ethics and privacy','Risk assessment and mitigation section included'],['10-12 minute live demo and Q&A','Presentation PDF, speaking notes, fixed demo samples and rehearsal checklist'],['Docker preferred','Optional Dockerfile included; Docker unavailable here, so build/run remains unverified']], [155,335])
sub('Points to confirm with the lecturer')
p('The overview says the final presentation occurs in Week 7 after submission, while the last requirement says Week 6. Confirm the actual date and slot. October 14, 2026 appears as both assignment date and sample submission date; the report does not treat that template date as your actual submission date.')
p('The data instruction mentions partner data or realistic synthetic data. This project uses a public benchmark containing human recordings and synthetic speech generated by its authors. Confirm that this public real/synthetic benchmark satisfies the intended data requirement. No new speech-generation experiment or partner collection is claimed.')
p('The document specifies no report page count, paper publication, minimum reference count or mandatory REST API. A simple web UI is an allowed prototype. The accompanying research-websites image is a resource poster, not an additional grading checklist. It does not require using all listed websites or downloading 30 articles.')

page('2. Background, related work and data provenance')
p('XMAD-Bench studies whether audio deepfake detectors generalize when data sources and generation methods differ between training and testing [1]. That motivates reporting separate familiar-domain and different-domain results here instead of relying on one aggregate score.')
p('Wav2Vec2 learns speech representations through self-supervision [2]. This project uses the torchaudio base bundle, documented as pretrained on 960 hours of unlabeled LibriSpeech audio [5]. The reuse of this speech representation is the transfer-learning component. The backbone stays frozen; only the classification head learns the binary task.')
p('AASIST investigates artifacts across spectral and temporal information using graph attention [3]. It provides context for anti-spoofing research. This project does not implement AASIST or compare its published scores directly, because the models and evaluation conditions differ.')
table([['Source','Relevance','Used in this work'],['XMAD-Bench [1,4]','Cross-domain evaluation and labelled audio','English real/fake data and official test partitions'],['wav2vec 2.0 [2,5]','Pretrained speech representations','Frozen base backbone plus new classifier'],['AASIST [3]','Specialized audio spoofing architecture','Related work only; not implemented']], [115,180,195])
sub('Data origin and synthetic generation')
p('English data were downloaded from the XMAD-Bench release [4]. The raw archive remains separate from processed manifests. The downloaded snapshot is b74829ad779592e033ebc73be23c7959bf808aae. The local preparation uses the release metadata is_fake labels, with 0 for Real and 1 for Fake, and cross-checks metadata against file locations and generator fields.')
p('The English release includes CommonVoice and M-AILABS sources [4]. Locally audited training fake-generator labels are xtts_v2 and vits+knn. Cross-domain metadata labels include vits+openvoice, vallex, glowtts+freevc and yourTTS. These are third-party synthetic recordings. Exact generation pipelines belong to the dataset authors and are documented in their release; this implementation does not reproduce or claim authorship of that generation process.')
p('The dataset card states CC BY-NC-SA 4.0 for source code and models [4]. Do not interpret that wording as a blanket determination of rights over every underlying recording. Retain attribution, consult the original audio-source terms before redistribution and provide source links rather than uploading the full raw archive with the report.')

page('3. Dataset preparation and split design')
table([['Split','Recordings','Real','Fake','Speakers'],['Training','69,550','34,775','34,775','796'],['Development','5,450','2,725','2,725','89'],['In-domain test','21,368','10,684','10,684','222'],['Cross-domain test','39,690','19,845','19,845','3']], [130,90,90,90,90])
p('The official CommonVoice train partition has 75,000 recordings. GroupShuffleSplit holds out 10% of its speaker IDs using seed 42. This produces a development split containing 5,450 recordings; the fraction refers to speakers, not recordings. Real/fake source pairs remain together.')
p('The official CommonVoice val partition is preserved as the in-domain test. The M-AILABS English recordings form the cross-domain test. Neither test selects an epoch. eval.csv is a byte-identical compatibility alias of test_ood.csv, and must not be counted as an additional test set.')
sub('Audit and reproducibility')
p('Preparation validates ZIP entry paths and CRCs, checks expected audio/metadata coverage and label consistency, and loads every model-input window. All 136,058 recordings passed. No invalid audio, overlapping speaker IDs or exact duplicate processed waveforms were found across splits. The audit hashes model-input waveforms; it does not exclude every near-duplicate or prove complete independence of all source content.')
p('All original recordings are mono at 16 kHz. Their total original duration is about 230.45 hours, with individual durations ranging from about 0.747 to 19.14 seconds. Manifests, summary.json, audio_audit.jsonl and preparation_status.json preserve the split and inspection evidence.')
code('Audio: dataset/raw/XMAD-Bench/en\nManifests: artifacts/xmad_en/manifests\nPreparation: .\\.venv\\Scripts\\python.exe -m voice_detection.xmad')
p('Manifests contain file paths, recording IDs, speaker IDs, attack labels and binary targets. Raw audio files remain unchanged. On another computer, re-run preparation or rebase the absolute manifest paths to the copied dataset root before training.')

page('4. Preprocessing and model architectures')
sub('Shared audio preprocessing')
p('load_audio() decodes with SoundFile, averages stereo channels when needed, and resamples to 16 kHz. It selects the center four seconds from long recordings and repeats short recordings to reach 64,000 float samples. It rejects silent, nonfinite or extremely short inputs. The same function serves training, evaluation and uploads. Only the center window contributes to a prediction, which limits coverage of long or mixed recordings.')
sub('CNN baseline')
p('The CNN converts waveforms into 64-band log-mel spectrograms using FFT size 512 and hop length 160, then normalizes each example. Three convolution blocks have 16, 32 and 64 channels. Each block uses a 3x3 convolution, batch normalization, ReLU and max pooling. Adaptive average pooling and flattening produce a fixed vector. Dropout with probability 0.3 precedes the final 64-to-2 classifier. All CNN parameters learn from scratch.')
sub('Frozen Wav2Vec2 transfer model')
p('The pretrained Wav2Vec2 base bundle [2,5] supplies the final hidden representation. Mean and standard-deviation pooling across time produce a 1,536-dimensional vector. A head with LayerNorm, a 1,536-to-128 linear layer, ReLU, dropout 0.3 and a 128-to-2 layer learns the labels. The backbone remains in evaluation mode with gradients disabled. The implementation extracts train/development embeddings once per run before fitting the head.')
sub('Prediction rule')
p('Softmax produces Real and Fake scores. A Fake score of at least 0.5 gives a raw Fake label. Scores are uncalibrated and can be very confident on incorrect inputs. The website marks scores between 0.4 and 0.6 as inconclusive using a display heuristic, but all research metrics retain the 0.5 threshold. Model agreement is not proof of authenticity.')
sub('What the comparison tests')
p('Both methods receive the same waveform windows and data partitions. The experiment compares two complete approaches, not equal parameter budgets or equal training compute. Wav2Vec2 brings external pretraining data; CNN does not. This distinction is part of the comparison and should be stated when interpreting performance.')

page('5. Experimental setup and implementation')
table([['Setting','Value'],['Completed run','20261205_101420_772501'],['Training / development inputs','Full prepared splits; no subset limit'],['Seed / input duration','42 / four seconds'],['Optimizer / learning rate','AdamW / 0.001; default AdamW weight decay 0.01'],['Loss','Class-weighted cross entropy; equal class counts give equal weights'],['CNN / Wav2Vec2 batch size','8 / 2'],['Maximum epochs / patience','20 / five epochs without improved development macro F1'],['Completed / best epochs','CNN: 7 / 2; transfer head: 10 / 5'],['GPU / PyTorch','RTX 3050 Laptop GPU / 2.7.1+cu128'],['CUDA / Python','12.8 / 3.12.10'],['Evaluation','CUDA, batch size 1, four threads, three warm-up passes']], [180,310])
p('Checkpoint selection uses development macro F1. No evaluation test threshold was tuned in this experiment. Early stopping means both training runs finish before the maximum 20 epochs. The best checkpoints, rather than the final epoch weights, feed the held-out tests.')
sub('Code responsibilities')
p('voice_detection/xmad.py prepares and audits data; audio.py standardizes inputs; data.py reads manifests and creates AudioDataset samples; models.py defines architectures; pipeline.py trains and evaluates; train_gpu.py coordinates CUDA runs. detector/forms.py validates uploads, views.py handles requests, service.py loads cached checkpoints and predicts, and index.html presents results. webapp/settings.py reads VOICE_CHECKPOINT_DIR.')
p('The run records package versions in environment.txt, settings/status in experiment.json, progress in training.log and per-epoch histories next to the checkpoints. Python, NumPy and PyTorch seeds are fixed, but full cross-platform deterministic reproducibility is not established. A single seed is reported, without multi-run uncertainty intervals.')
code('.\\.venv-gpu\\Scripts\\python.exe train_gpu.py --manifests artifacts/xmad_en/manifests --epochs 20 --evaluate')
p('This command creates a new run. It is not required to open the existing website and does not resume an interrupted optimizer state.')

page('6. Evaluation definitions and complete results')
p('Accuracy counts all correct labels. Precision measures the proportion of predicted Fake recordings that are truly Fake; recall measures the proportion of true Fake recordings detected. F1 is their harmonic mean. Macro F1 averages the Real and Fake class F1 scores. ROC AUC measures how well continuous Fake scores rank the two classes over thresholds. Fake is the positive class.')
table([['Test / model','Acc. %','Prec. %','Recall %','F1 %','Macro F1 %','AUC']]+[[('ID' if m['domain']=='in_domain' else 'OOD')+' / '+('CNN' if m['model']=='cnn' else 'W2V2')]+[f"{m[k]*100:.2f}" for k in ['accuracy','precision','recall','f1','macro_f1']]+[f"{m['roc_auc']:.4f}"] for m in metrics],[112,63,63,63,63,66,60])
p('ID denotes the in-domain test (21,368 recordings). OOD denotes the cross-domain test (39,690 recordings). Scores come from the saved full evaluation. ROC AUC was added from the original saved prediction probabilities without retraining, flipping scores, altering labels or selecting a new threshold.')
table([['Test / model','Mean latency (ms)','95th percentile (ms)']]+[[('ID' if m['domain']=='in_domain' else 'OOD')+' / '+('CNN' if m['model']=='cnn' else 'Wav2Vec2'),f"{m['mean_inference_ms']:.2f}",f"{m['p95_inference_ms']:.2f}"] for m in metrics],[220,135,135])
p('Latency includes disk decoding, preprocessing, forward execution and retrieving the CPU result. It excludes model loading, network upload and warm-up. CUDA synchronization surrounds each timed example. The web service currently uses CPU, so its displayed processing times should not be presented as identical to these GPU measurements.')
p('For a confusion matrix with rows Actual Real/Fake and columns Predicted Real/Fake, the upper-right count is a human recording incorrectly flagged Fake. The lower-left count is a fake recording incorrectly classified Real. The matrices on page 10 make these error types explicit.')
sub('Metric evidence')
p('The original per-record predictions remain in the run reports. Supplemental evidence/final_metrics.csv contains the full metric table with ROC AUC. The build script verifies that saved probabilities reproduce the original threshold labels, accuracy, F1 and confusion matrices before producing the report.')

page('7. Results analysis and generalization')
image('accuracy.png',490)
p('CNN achieves the highest in-domain accuracy, but its accuracy drops by 47.05 percentage points cross-domain. Wav2Vec2 drops by 28.27 points and exceeds CNN cross-domain accuracy by 15.77 points. This supports the value of frozen pretrained speech features under this tested shift, while leaving considerable error.')
image('roc_curves.png',490)
p('The cross-domain CNN AUC of 0.4423 is below 0.5 for the original Fake score direction. This indicates poor score ranking under this shift. No post-test score inversion is reported as a new result. Wav2Vec2 AUC is 0.7598 cross-domain, compared with 0.9958 in-domain. Strong performance on familiar generators is therefore insufficient evidence for deployment on arbitrary recordings.')

page('8. Confusion matrices and false alarms')
for domain in ['in_domain','cross_domain']:
    a=Image(str(FIG/f'{domain}_cnn_confusion.png'),width=240,height=198)
    b=Image(str(FIG/f'{domain}_transfer_confusion.png'),width=240,height=198)
    story.append(Table([[a,b]],colWidths=[245,245]))
    htmlparts.append(f'<img src="figures/{domain}_cnn_confusion.png"/><img src="figures/{domain}_transfer_confusion.png"/>')
p('On the cross-domain test, CNN falsely flags 14,669 of 19,845 genuine recordings (73.92%). Wav2Vec2 falsely flags 9,595 (48.35%). Fake recall is 79.70% for CNN and 85.67% for Wav2Vec2. High fake recall alone would conceal serious harm to genuine speakers, so both classes and false alarms must be discussed.')
p('A real personal voice can receive a Fake prediction even when file handling and labels are correct. The measured generalization gap offers a concrete explanation. The current experiment does not establish robustness to microphone changes, compression, different accents, background noise, new languages or mixed real/generated recordings.')

page('9. Ethics, privacy and limitations')
table([['Risk','Implemented measure / remaining action'],['False accusations','Display model predictions and scores rather than an authenticity guarantee. Retain human review; present false-positive counts.'],['Voice privacy and consent','Use public benchmark audio or recordings with permission. App has no permanent upload archive or automatic training reuse; request handling can use temporary files.'],['Language and speaker bias','State English-only scope and three cross-domain speaker IDs. No subgroup fairness validation or Persian/Dari claims.'],['Misleading confidence','Scores are uncalibrated. The 40-60% display band is a heuristic, not a statistical confidence interval.'],['Data/source rights','Attribute benchmark and pretrained model, retain metadata, and inspect source terms before redistribution.'],['File and service misuse','Limit uploads to 10 MB, supported extensions and 60 seconds; validate decoding and CSRF. Local demo only; no public hardening claimed.'],['Benchmark overfitting','Keep tests outside checkpoint selection. Any future iteration informed by these results needs transparent reporting and fresh final evaluation.']], [130,360])
p('Limitations include one seed, no significance test or speaker-cluster confidence intervals, frozen rather than fully fine-tuned Wav2Vec2, center-window analysis, no out-of-distribution detection, and no calibrated probabilities. Recordings within a speaker are correlated, especially with only three cross-domain speakers; file counts should not be confused with independent population coverage.')
p('The prototype does not perform autonomous fraud decisions, disciplinary judgments or forensic authentication. The preferred use is a local educational demonstration of model comparison and domain shift. Improving performance would require more diverse training sources, carefully designed augmentation and stronger held-out evaluation, not an unsupported change to displayed confidence.')

page('10. Deployment, verification and demonstration')
p('The Django UI satisfies the assignment option of a simple runnable web demo. It accepts WAV, FLAC and OGG recordings, checks uploads, uses the same audio preprocessing as training, and compares the two classifiers on the same upload. The upload is rewound before the second model. Checkpoints are cached in the process.')
code('cd "D:\\2end semester\\Deep\\project"\n$env:VOICE_CHECKPOINT_DIR = "artifacts/runs/20261205_101420_772501/checkpoints"\n.\\.venv-gpu\\Scripts\\python.exe manage.py runserver 127.0.0.1:8000')
p('Open http://127.0.0.1:8000/. Keep the terminal open; Ctrl+C stops the server. Start_VoiceCheck.ps1 is a convenience launcher for the same run. There is no need to download the dataset or retrain to make a prediction with existing checkpoints.')
sub('Verification and live demonstration')
p('The current code passes 16 Django/application tests and 4 dataset-preparation tests. The submission build validates full saved prediction metrics and computes AUC. A real-checkpoint request test is recorded in evidence/verification.json when the accompanying verification step is run. Unit tests do not replace held-out model evaluation.')
p('Use the four files in demo_samples. Their selection is deterministic: the lexicographically first recording ID for each label in each test domain, without selecting for model correctness. The accompanying CSV records dataset truth and saved raw predictions. These previously evaluated samples demonstrate the UI, not a fresh independent accuracy experiment.')
sub('Optional Docker')
p('A CPU Dockerfile and .dockerignore are supplied. The image copies only application code and dependencies, and expects trained checkpoints mounted read-only at /models. Docker is not available in this environment, so its build and runtime are unverified. Local Django deployment remains the tested submission path. This container uses the development server and is not a public production deployment [6].')
p('Build and run commands are included in DEPLOYMENT.txt. The raw dataset is not required inside the inference container. Internet is needed to install dependencies during the first build; existing checkpoints already contain model weights for inference.')

page('11. Conclusion and references')
p('This project implements, trains, evaluates and deploys a focused deep-learning prototype in the Security domain. It compares a lightweight spectrogram CNN with frozen Wav2Vec2 transfer learning on fixed English XMAD splits. In-domain accuracy favors CNN, while cross-domain accuracy and AUC favor Wav2Vec2. The marked performance drop across domains is the main scientific finding and a practical reason for cautious use.')
p('The prototype and measured comparison satisfy the technical core of the assignment. Final submission still requires confirming the actual presentation date and acceptance of the public benchmark, entering the actual submission date, rehearsing the live demo and answering questions personally. A published paper is not stated as mandatory in the supplied instruction sheet.')
sub('References')
for i,(title,url) in enumerate(refs,1):
    p(f'[{i}] {escape(title)} <link href="{url}">{url}</link>')
sub('Local evidence')
p('Completed run: artifacts/runs/20261205_101420_772501. Dataset audit: artifacts/xmad_en/manifests/summary.json. Supplemental metrics, charts and verification: output/submission/evidence and figures. Assignment source: the user-supplied Project_instruction.pdf, pages 1-2. Report figures are generated from saved predictions from this project, rather than copied from published benchmark results.')
save_pdf('VoiceCheck_Project_Report.pdf',TITLE)
(OUT/'VoiceCheck_Project_Report.html').write_text('<!doctype html><html><head><meta charset="utf-8"><title>'+TITLE+'</title><style>body{font:18px/1.55 Georgia,serif;max-width:950px;margin:55px auto;padding:20px;color:#172d3d}h2{margin-top:2em}table{border-collapse:collapse;width:100%;font-size:15px}td{border-bottom:1px solid #ccc;padding:9px}tr:first-child{background:#e6edf1;font-weight:bold}img{max-width:100%}pre{white-space:pre-wrap;background:#f1f4f6;padding:15px;font-size:13px}</style></head><body><h1>'+TITLE+'</h1><p>'+NAME+' / '+SID+'<br>Lecturer: '+LECTURER+'<br>'+DATE+'</p>'+''.join(htmlparts)+'</body></html>',encoding='utf-8')

# Editable offline HTML and a PDF deck, with separate speaker notes below.
slides=[
 ('AI-generated voice detection','Deep Learning project',[
 'CNN baseline and frozen Wav2Vec2 transfer learning',NAME+'  /  '+SID,'Lecturer: '+LECTURER,'Afghan International Islamic University'],
 'Introduce the problem as a Security prototype. Explain that the study compares two methods and tests generalization. State that the results are completed experiments, with limitations.',30),
 ('Can a detector handle unfamiliar audio?','Problem and intended user',[
 'A reviewer uploads a suspicious English speech recording','Two models provide scores for human investigation','Research question: does pretraining improve cross-domain detection?'],
 'Explain a plausible reviewer workflow without claiming institutional adoption. A warning helps prioritize review, but a false accusation can harm the speaker. This motivates testing a different domain.',45),
 ('The experiment uses 136,058 recordings','English XMAD-Bench only',[
 'Train: 69,550    Development: 5,450','In-domain test: 21,368    Cross-domain test: 39,690','Each split is balanced between Real and Fake','Different speakers across splits, paired sources kept together'],
 'Explain train, development and test roles. The official CommonVoice val partition is held out as the in-domain test; M-AILABS is cross-domain. Mention that the cross-domain set has only three speakers. Source: report section 3 and local dataset summary; XMAD paper [1].',55),
 ('Both models receive the same input','Audio preprocessing',[
 'Decode speech, mix to mono and resample to 16 kHz','Select the middle four seconds or repeat a shorter input','Each model receives 64,000 samples','Only this window contributes to the prediction'],
 'Describe how using the same preparation makes the comparison interpretable. Do not imply full recording analysis or a learned speech-activity detector. Source: voice_detection/audio.py.',40),
 ('Two approaches learn different representations','CNN and transfer learning',[
 'CNN: log-mel spectrogram, three convolution blocks, classifier','Wav2Vec2: pretrained backbone remains frozen','Mean/std features feed a small trainable classifier head','This is feature-based transfer learning, not full fine-tuning'],
 'Explain that the CNN learns from scratch while Wav2Vec2 brings prior speech knowledge. Only the Wav2Vec2 head updates. Source: models.py, pipeline.py and wav2vec 2.0 [2]; torchaudio bundle [5].',60),
 ('Validation chooses each saved checkpoint','Training protocol',[
 'Same train/dev splits, seed 42 and AdamW at 0.001','GPU: RTX 3050 Laptop, CNN batch 8, transfer batch 2','Stop after five epochs without improved dev macro F1','CNN: best epoch 2    Wav2Vec2: best epoch 5'],
 'Define one epoch and early stopping briefly. The runs completed after seven and ten epochs. Held-out tests did not choose the best checkpoint. Source: experiment.json and histories for the completed run.',45),
 ('Cross-domain accuracy is much lower','CNN wins in-domain, Wav2Vec2 wins cross-domain',[
 'In-domain accuracy: CNN 99.94%, Wav2Vec2 96.93%','Cross-domain accuracy: CNN 52.89%, Wav2Vec2 68.66%','Cross-domain AUC: CNN 0.4423, Wav2Vec2 0.7598','Cross-domain mean GPU time: CNN 11.44 ms, Wav2Vec2 32.07 ms'],
 'Spend time on the generalization gap. Transfer improves cross-domain accuracy by 15.77 percentage points, but 68.66% still leaves many errors. AUC uses the continuous saved Fake scores, with no inversion or threshold tuning. Source: evidence/final_metrics.csv.',65),
 ('False alarms affect genuine speakers','Cross-domain mistakes',[
 'CNN flags 14,669 of 19,845 human recordings as Fake','Wav2Vec2 flags 9,595 of 19,845 human recordings as Fake','Fake recall: CNN 79.70%, Wav2Vec2 85.67%','Report both classes, rather than fake recall alone'],
 'Use the matrix to explain actual versus predicted labels. The error rates explain why a real personal recording can be flagged Fake. A score near 100% is not proof. Source: cross-domain metrics JSON and predictions.',50),
 ('The local web demo compares both models','Live demonstration',[
 'Open http://127.0.0.1:8000/','Select Compare both models and upload a prepared sample','Show a Real example and a Fake example','Show a cross-domain sample and explain any error'],
 'Switch to the already running browser. Use demo_samples and labels_and_saved_predictions.csv. Show the file name, dataset truth and model output separately. A failed prediction remains a valid demonstration. Explain the review band and return to the slides. Allow two minutes.',120),
 ('Privacy and bias limit appropriate use','Ethics and limitations',[
 'Use recordings with permission and avoid permanent upload storage','Scores require human review and are uncalibrated','English only, one seed, three cross-domain speakers','No claims about Persian/Dari or forensic authenticity'],
 'Separate implemented checks from future work. The app validates size, duration, decoding and CSRF, but remains a local development demo. Source: report section 9 and application code.',45),
 ('The prototype meets the technical objectives','Conclusion and questions',[
 'Implemented two models, full held-out evaluation and Django upload UI','Frozen speech features improved this cross-domain comparison','Future work: more training diversity and fresh held-out evaluation','Question: how should we reduce false alarms on human speech?'],
 'Conclude using the measured result, not a universal performance claim. Invite questions. Be ready to explain frozen transfer learning, data leakage, AUC and why CNN loses cross-domain performance. Source: report conclusions.',35),
 ('References and experiment evidence','Backup slide',[
 'Ciobanu et al., XMAD-Bench, Findings of EACL 2026','Baevski et al., wav2vec 2.0, 2020','Jung et al., AASIST, 2021','Saved run: 20261205_101420_772501'],
 'Use this slide during questions. Full direct links and citations are in the report. Related work supplies context; published scores are not compared as if they used this exact protocol.',0),
]

def draw_par(c,text,x,y,w,size=21,color='#233d4f',bold=False):
    st=ParagraphStyle(name='s',fontName='Helvetica-Bold' if bold else 'Helvetica',fontSize=size,leading=size*1.3,textColor=colors.HexColor(color))
    para=Paragraph(escape(text).replace('\n','<br/>'),st);ww,hh=para.wrap(w,500);para.drawOn(c,x,y-hh);return hh
slide_pdf=OUT/'VoiceCheck_Presentation.pdf'
c=Canvas(str(slide_pdf),pagesize=(960,540));c.setTitle(TITLE+' - Presentation');c.setAuthor(NAME)
htmlslides=[]
for n,(title,subtitle,bullets,notes,seconds) in enumerate(slides,1):
    c.setFillColor(colors.HexColor('#f6f8fa'));c.rect(0,0,960,540,fill=1,stroke=0)
    draw_par(c,title,45,495,875,size=29,bold=True,color='#13354b')
    draw_par(c,subtitle,45,446,875,size=17,color='#146858')
    y=379
    if n==7:
        c.drawImage(str(FIG/'accuracy.png'),40,128,width=530,height=228,preserveAspectRatio=True,mask='auto')
        draw_par(c,'Cross-domain ROC AUC',610,365,300,size=20,bold=True)
        draw_par(c,'CNN 0.4423\nWav2Vec2 0.7598',610,325,300,size=21)
        draw_par(c,'Mean GPU inference',610,237,300,size=20,bold=True)
        draw_par(c,'CNN 11.44 ms\nWav2Vec2 32.07 ms',610,197,300,size=21)
        draw_par(c,'Same held-out recordings, original scores and 0.5 classification threshold',60,83,840,size=14,color='#607389')
    elif n==8:
        c.drawImage(str(FIG/'cross_domain_cnn_confusion.png'),75,126,width=350,height=289,preserveAspectRatio=True,mask='auto')
        c.drawImage(str(FIG/'cross_domain_transfer_confusion.png'),515,126,width=350,height=289,preserveAspectRatio=True,mask='auto')
        draw_par(c,'Human speech flagged Fake: CNN 73.92%, Wav2Vec2 48.35%',65,115,830,size=20)
        draw_par(c,'Actual labels are rows. Predicted labels are columns.',65,76,830,size=14,color='#607389')
    else:
        for line in bullets:
            h=draw_par(c,line,60,y,830,size=23 if n==1 else 21);y-=h+23
    c.setFont('Helvetica',10);c.setFillColor(colors.HexColor('#607389'))
    c.drawString(45,25,'Deep Learning project - '+NAME);c.drawRightString(915,25,str(n))
    c.showPage()
    body=''.join('<p>'+html.escape(b)+'</p>' for b in bullets)
    if n==7:
        body='<img src="figures/accuracy.png" style="width:550px;float:left;margin-right:25px"/><p>Cross-domain AUC<br>CNN 0.4423<br>Wav2Vec2 0.7598</p><p>GPU latency<br>CNN 11.44 ms<br>Wav2Vec2 32.07 ms</p>'
    if n==8:
        body='<img src="figures/cross_domain_cnn_confusion.png" style="width:410px"/><img src="figures/cross_domain_transfer_confusion.png" style="width:410px"/><p style="font-size:18px;margin:0">Human speech flagged Fake: CNN 73.92%, Wav2Vec2 48.35%</p>'
    htmlslides.append('<section><h1>'+html.escape(title)+'</h1><h2>'+html.escape(subtitle)+'</h2>'+body+'<footer>'+str(n)+' / '+str(len(slides))+'</footer></section>')
c.save()
(OUT/'VoiceCheck_Presentation.html').write_text('''<!doctype html><html><head><meta charset="utf-8"><title>VoiceCheck presentation</title><style>body{margin:0;background:#d7dfe5;font-family:Arial,sans-serif;color:#13354b}section{position:relative;box-sizing:border-box;background:#f6f8fa;width:960px;height:540px;padding:35px 45px;margin:20px auto;break-after:page}h1{font-size:32px;margin:0 0 12px}h2{font-size:20px;color:#146858;font-weight:normal;margin:0 0 35px}p{font-size:24px;margin:22px 15px}footer{position:absolute;bottom:20px;font-size:13px} @media print{body{background:white}section{margin:0} @page{size:960px 540px;margin:0}}</style></head><body>'''+''.join(htmlslides)+'</body></html>',encoding='utf-8')

# Speaker notes and viva preparation are a separate document, not tiny slide text.
story=[];htmlparts=[]
page('Presentation script and live-demo rehearsal')
p(NAME+' / '+SID+'<br/>Lecturer: '+LECTURER+'<br/>Prepared '+DATE)
p('The main slides allow about 11 minutes 30 seconds including a two-minute demo. The references slide is backup. Rehearse aloud and adjust to the confirmed presentation slot. The assignment says 10-12 minutes plus Q&amp;A, but its week number is inconsistent.')
for i,(title,subtitle,bullets,notes,seconds) in enumerate(slides,1):
    if i==7:page('Presentation script, continued')
    sub(f'Slide {i}: {title}'+(f' ({seconds} seconds)' if seconds else ' (backup)'))
    p(notes)
page('Demo procedure and expected evidence')
p('Before class, run the server with the completed English checkpoints and test one upload. Keep the checkpoint folder and demo samples on the same computer. The PDF slides and existing checkpoints allow an offline demonstration after dependencies are installed.')
code('cd "D:\\2end semester\\Deep\\project"\n.\\Start_VoiceCheck.ps1')
p('If PowerShell blocks scripts, use the direct startup commands in DEPLOYMENT.txt rather than changing system-wide execution policy. Open http://127.0.0.1:8000/. Select Compare both models. Upload in_domain_real.wav, then in_domain_fake.wav. If time permits, upload cross_domain_real.wav and explain the output without hiding mistakes.')
table([['Sample','Truth','Saved CNN','Saved Wav2Vec2']]+[[s['filename'],s['dataset_label'],s['cnn_prediction'],s['transfer_prediction']] for s in samples],[190,70,110,120])
p('The labels come from benchmark metadata. The predictions come from the existing test evaluation at threshold 0.5. Website CPU scores may differ slightly in floating-point rounding, and its review band may show Inconclusive instead of the raw label. The demo samples were chosen by sorted ID within each label/domain, without filtering for correct predictions.')
sub('What to say during the upload')
p('Explain that the browser sends the file to Django, which validates the upload, applies the same four-second audio preprocessing, runs both saved models, and displays the results. Distinguish dataset truth from the classifier output. When a model is wrong, connect that error to the cross-domain confusion matrix instead of calling the application broken.')
sub('If the live demo fails')
p('Read the terminal error. If port 8000 is busy, use 8001 and open the matching browser address. If models are missing, check VOICE_CHECKPOINT_DIR. Show the saved evaluation figures and explain the code flow while fixing the issue; do not describe saved figures as a live successful request. Keep a backup copy of the report and slides on USB.')
page('Likely questions and answers')
qa=[
 ('Why use Wav2Vec2?','It reuses pretrained speech features. In this experiment it improves cross-domain accuracy over CNN, while adding inference cost. It does not win in-domain.'),
 ('Did you fine-tune the whole pretrained model?','No. The backbone is frozen. Only the new binary classification head learns from XMAD labels.'),
 ('Why does the CNN reach 99.94% but fail on personal audio?','The high score is on the in-domain test. Cross-domain testing changes sources and generation methods, and reveals a large generalization gap. Personal recordings can differ further.'),
 ('How did you avoid leakage?','Speaker-based development splitting, preserved official tests, source-pair grouping, and processed-waveform duplicate checks. These checks do not prove every near-duplicate or content dependency is absent.'),
 ('What is AUC?','ROC AUC summarizes ranking quality across decision thresholds. It uses continuous Fake scores, whereas accuracy and F1 here use threshold 0.5.'),
 ('Why is the cross-domain CNN AUC below 0.5?','Its original Fake scores rank the classes poorly under this shift. We report the original score direction rather than flipping scores after inspecting the test.'),
 ('Does 100% Fake mean certainty?','No. Softmax outputs are uncalibrated model scores. Both models can be confidently wrong.'),
 ('Did you generate the dataset?','No. We use public benchmark human and synthetic recordings and document the authors\' generation metadata and source release.'),
 ('Is the system fair across languages?','That is not established. This is an English-only experiment with no subgroup fairness evaluation and only three cross-domain speakers.'),
 ('Can this be used in production?','This is a local course prototype. Public deployment would require stronger validation, service hardening, privacy controls and a more reliable model.'),
 ('What did the code tests prove?','They verify expected file, preprocessing and web behavior. Model performance comes from full held-out evaluations, not unit tests.'),
 ('What would you improve next?','Diversify training sources, evaluate augmentation or fine-tuning with the development set, and use fresh untouched evaluation data to measure genuine improvement.'),
]
for q,a in qa:sub(q);p(a)
save_pdf('VoiceCheck_Presentation_Notes.pdf','VoiceCheck presentation notes and questions')

story=[];htmlparts=[]
page('What your lecturer wants and what to submit')
p(NAME+' / '+SID+'<br/>Lecturer: '+LECTURER+'<br/>Deep Learning, Department of Artificial Intelligence')
p('The assignment asks you to design, implement and demonstrate one focused deep-learning prototype. Your selected domain is Security. Your working code is the implementation part; the report, evidence and presentation explain and demonstrate that work.')
table([['Requirement','Prepared material'],['Problem / target user','Report abstract and objectives'],['Data and generation documentation','Report sections 2-3, dataset audit and source attribution'],['Deep-learning model','CNN and frozen Wav2Vec2 method descriptions plus source code'],['Runnable demo','Django app, Start_VoiceCheck.ps1 and DEPLOYMENT.txt'],['Held-out metrics','Report sections 6-8, figures and evidence/final_metrics.csv'],['Ethics / privacy / bias','Report section 9'],['10-12 minute presentation and Q&A','Presentation PDF/HTML, speaking notes and demo samples'],['Preferred Docker container','Dockerfile and instructions; build/run not verified here']], [170,320])
sub('What is not stated as mandatory')
p('The sheet does not require journal publication, a specific report length, a minimum number of articles, a REST API in addition to a web UI, or production deployment. A research-style report is a useful way to organize the required evidence, but it is not an instruction to claim publication.')
sub('About the attached websites image')
p('The image lists research discovery/download services. Use original papers, official repositories and lawful open-access copies for references. The poster is not the lecturer\'s grading checklist and does not mean you must use every site.')
page('Your remaining actions before hand-in')
p('<b>1. Confirm the schedule.</b> The assignment overview says Week 7, while its presentation bullet says Week 6. Ask for the actual presentation date and duration. The sample cover date is not an automatically confirmed deadline.')
p('<b>2. Confirm data acceptance.</b> Explain that XMAD is a public benchmark with human and author-generated synthetic speech. The sheet names partner data or synthetic data, so obtain confirmation that this use meets the lecturer\'s intent. No partner collaboration or new synthesis is claimed.')
p('<b>3. Enter the actual submission date.</b> The report includes your name, ID and lecturer correctly, and marks the submission date for confirmation. The editable HTML can be changed if a different cover layout is required.')
p('<b>4. Rehearse personally.</b> Read the report and notes, run the exact web command, explain the false alarms and answer the viva questions. Preparing documents cannot replace your live presentation and understanding.')
p('<b>5. Submit the runnable code with weights.</b> The compact documents ZIP does not include large model checkpoints or the raw dataset. Include cnn.pt and transfer.pt separately, or demonstrate on this computer. Give the dataset source and manifests; confirm file-size and sharing rules before uploading raw audio.')
sub('Files to hand in')
table([['Item','Location'],['Main report','VoiceCheck_Project_Report.pdf (editable HTML also included)'],['Slides / speaking preparation','VoiceCheck_Presentation.pdf, .html and Presentation_Notes.pdf'],['Metrics and plots','evidence/ and figures/'],['Runnable source','Source folder in ZIP, or the project folder excluding virtual environments'],['Trained weights','artifacts/runs/20261205_101420_772501/checkpoints/cnn.pt and transfer.pt'],['Demo recordings','demo_samples/ and labels_and_saved_predictions.csv'],['Run instructions','DEPLOYMENT.txt and Start_VoiceCheck.ps1']], [150,340])
p('Docker is preferred, so its unverified state does not negate the tested local web prototype. Do not tell the lecturer it was container-tested until a real Docker build and request have succeeded.')
save_pdf('START_HERE_Lecturer_Requirements.pdf','Lecturer requirements and submission checklist')

deployment=r'''VOICECHECK - LOCAL DEMONSTRATION AND OPTIONAL DOCKER
Student: Mesbahuddin Noori / T01000692
Lecturer: Abdulmalik Mohammed

LOCAL RUN (tested path; existing project computer)
Open PowerShell in D:\2end semester\Deep\project and enter:

$env:VOICE_CHECKPOINT_DIR = "artifacts/runs/20261205_101420_772501/checkpoints"
.\.venv-gpu\Scripts\python.exe manage.py runserver 127.0.0.1:8000

Open http://127.0.0.1:8000/. Ctrl+C stops it.
Alternative: .\Start_VoiceCheck.ps1
If execution policy blocks the script, use the direct commands above.
To use port 8001, change both the server command and browser address.

NEW COMPUTER
Install Python 3.12 and create a virtual environment. Install compatible
torch==2.7.1 and torchaudio==2.7.1 (CPU is sufficient for the website),
then pip install -r requirements.txt. Copy both trusted checkpoint files.
Set VOICE_CHECKPOINT_DIR to their folder before running manage.py.
The raw dataset is not required for inference. New training requires data,
working CUDA for train_gpu.py, and manifests pointing to existing files.

OPTIONAL DOCKER - PREPARED, NOT BUILT OR RUN HERE
Docker was not available in the environment. Install/enable it separately
if you want to validate the preferred container option. Do not claim it was tested.
Run from the original project root, where Dockerfile is located:

docker build -t voicecheck-demo .
$modelPath = (Resolve-Path 'artifacts/runs/20261205_101420_772501/checkpoints').Path
docker run --rm -p 127.0.0.1:8000:8000 --mount "type=bind,source=$modelPath,target=/models,readonly" voicecheck-demo

Then open http://127.0.0.1:8000/. Check a real upload before calling it validated.
This uses CPU inference and the Django development server for a local demo.
The build needs internet access. No raw dataset or checkpoints are baked in.
CPU Docker latency is not the reported CUDA evaluation latency.

MODEL RESULTS
The large checkpoints and raw dataset are deliberately not copied into the
compact submission ZIP. Include weights separately for a runnable hand-in.
Never load untrusted checkpoint files. Original full-evaluation artifacts
remain in artifacts/runs/20261205_101420_772501/reports/.
'''
(OUT/'DEPLOYMENT.txt').write_text(deployment,encoding='utf-8')
(OUT/'START_HERE.txt').write_text('''Read START_HERE_Lecturer_Requirements.pdf first.
Then read VoiceCheck_Project_Report.pdf.
Rehearse with VoiceCheck_Presentation.pdf and VoiceCheck_Presentation_Notes.pdf.
The HTML report and HTML slides are editable offline source files.
Charts and AUC come from saved full-test predictions; no new training ran.
The packet includes a source snapshot and optional Docker configuration.
Large model weights and raw data remain in the original project folder.
Confirm the actual deadline/presentation week and public-dataset acceptance.
Name: Mesbahuddin Noori / T01000692. Lecturer: Abdulmalik Mohammed.
Native slide-authoring/export tools were unavailable; local presentation
PDF and editable HTML are supplied instead of a native PowerPoint file.
''',encoding='utf-8')
(OUT/'references.txt').write_text('\n\n'.join(f'[{i}] {t}\n{u}' for i,(t,u) in enumerate(refs,1)),encoding='utf-8')

# Submission source snapshot excludes raw data, virtual environments and weights.
source=OUT/'source'
source.mkdir(exist_ok=True)
for name in ['voice_detection','detector','webapp','tests']:
    shutil.copytree(ROOT/name,source/name,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
for name in ['manage.py','project.py','train_gpu.py','requirements.txt','requirements-gpu.txt','Dockerfile','.dockerignore','Start_VoiceCheck.ps1','README.md','XMAD_ENGLISH_GUIDE.txt']:
    shutil.copyfile(ROOT/name,source/name)
for name in ['summary.json','preparation_status.json']:
    shutil.copyfile(ROOT/'artifacts/xmad_en/manifests'/name,OUT/'evidence'/name)
shutil.copyfile(RUN/'experiment.json',OUT/'evidence/experiment.json')
shutil.copyfile(RUN/'environment.txt',OUT/'evidence/environment.txt')
(OUT/'evidence/build_provenance.json').write_text(json.dumps(dict(run=str(RUN),date=DATE,student=NAME,
    note='No training or test threshold tuning. AUC derived from saved full-evaluation probabilities.',
    checked_predictions={f'{d}/{m}':len(rows) for (d,m),rows in allrows.items()},
    original_prediction_sha256={f'{d}/{m}':hashlib.sha256((RUN/'reports'/d/f'{m}_predictions.csv').read_bytes()).hexdigest() for d,m in allrows}),indent=2))
print('Built report, presentation, notes, requirements checklist, figures, AUC evidence, demo samples and source snapshot.')
print(OUT)
