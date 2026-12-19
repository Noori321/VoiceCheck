"""Create the offline editable HTML deck and a vector-text PDF counterpart."""
from pathlib import Path
import html
import json
import sys
from xml.sax.saxutils import escape

from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, Table, TableStyle
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor, white
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/final_20261210';OUT.mkdir(parents=True,exist_ok=True)
E=json.loads((ROOT/'artifacts/external_itw_20261210/evaluation/analysis.json').read_text())
WEB=json.loads((ROOT/'artifacts/external_itw_20261210/evaluation/website_policy.json').read_text())
W=E['models']['transfer'];C=E['models']['cnn']
def pct(x):return 'undefined' if x is None else f'{100*x:.2f}%'
def p(name):return next(x for x in W['policies'] if x['policy']==name and x['cutoff']==.2)
S=p('stability');MC=p('matched_margin_center_score');MM=p('matched_margin_mean_score')
CI=W['paired_bootstrap'][0]['mean_minus_center_balanced_error_95_percentile_interval']
slides=[]
def add(title,subtitle='',lines=None,headers=None,rows=None,source='',notes=''):
    if title.endswith('.') or subtitle.endswith('.'):raise ValueError('Heading ends with a period')
    slides.append(dict(title=title,subtitle=subtitle,lines=lines or [],headers=headers,rows=rows,source=source,notes=notes))
add('Does Temporal Window Aggregation Improve AI-Generated Speech Detection?',
    'Accuracy, review coverage and computational cost',
    ['Mesbahuddin Noori, T01000692','Lecturer: Abdulmalik Mohammed','Afghan International Islamic University','December 10, 2026'],
    notes='Introduce the question rather than promise that the proposed method works. This is a completed course project and a research evaluation manuscript.')
add('Which recordings should receive an automatic answer?',
    'A wrong Fake label can harm a genuine speaker',
    ['Question 1: Does averaging several windows reduce error?',
     'Question 2: Does stability beat simple score-margin review?',
     'Report error together with automatic coverage and processing cost.'],
    source='Project protocol and original model evaluations',
    notes='Explain that a referral is not a correct label. We have not measured what a human reviewer would do after referral.')
add('The experiment separates development and external data',
    'English only',headers=['Dataset subset','Recordings','Real','Fake'],rows=[
        ['XMAD training','69,550','34,775','34,775'],['XMAD development','5,450','2,725','2,725'],
        ['XMAD in-domain test','21,368','10,684','10,684'],['XMAD cross-domain test','39,690','19,845','19,845'],
        ['External In-the-Wild subset','1,000','500','500']],
    source='XMAD preparation audit; pinned Modulate In-the-Wild release',
    notes='The external subset has 54 speaker names. Its entire published 1,000-file cohort was scored, not the full original 31,779-file benchmark. The external protocol preceded model predictions.')
add('The models learn different representations',
    'The pretrained speech backbone stays frozen',
    headers=['CNN baseline','Wav2Vec2 transfer model'],rows=[
        ['64-band log-mel input','16 kHz waveform input'],
        ['Three convolution blocks','Frozen Wav2Vec2 BASE features'],
        ['Global pooling and classifier','Mean/std pooling, 128-unit head'],
        ['Learns from project training data','Only the small classifier head is trained']],
    source='Project source; Baevski et al., wav2vec 2.0',
    notes='Do not describe this as fine-tuning the entire backbone. CNN and Wav2Vec2 differ in pretraining and model capacity.')
add('One recording supplies up to three distinct windows',
    'Start, centre and end each provide four seconds',
    ['Resample to 16 kHz mono and repeat shorter inputs.',
     'Count identical waveform windows once in the mean.',
     'Raw Fake label: score at least 0.5.',
     'Short clips may provide only one distinct view.'],
    source='Shared audio preprocessing and window study',
    notes='Overlapping windows are correlated. They are not independent witnesses. Sampling three windows also does not inspect every second of a long recording.')
add('External scoring used fixed models and rules',
    'No external training or threshold tuning',
    ['Recorded checkpoint hashes and the source manifest before prediction.',
     'Checked all external crop hashes against 136,058 XMAD centre inputs.',
     'No exact matches, invalid files or exclusions were found.',
     'Speaker identity disjointness and pretraining exposure remain uncertain.'],
    source='External locked protocol and overlap audit',
    notes='Anonymous CommonVoice IDs cannot be matched reliably to public-figure names. Exact hashing does not detect every near duplicate or source overlap.')
add('In-domain accuracy did not predict external performance',
    'Original centre-window test results',headers=['Model','XMAD in-domain','XMAD cross-domain','External subset'],
    rows=[['CNN','99.94%','52.89%',pct(C['center']['accepted_accuracy'])],
          ['Wav2Vec2','96.93%','68.66%',pct(W['center']['accepted_accuracy'])]],
    lines=['The three cohorts differ in source and difficulty.'],
    source='Saved original predictions and locked external scoring',
    notes='These are cohort-specific accuracies, not a causal estimate of transfer learning. The original XMAD tests were inspected before the window study.')
add('Development averaging corrected seven errors overall',
    'Wav2Vec2 on 5,450 development recordings',headers=['Input','Accuracy','Errors'],rows=[
        ['Centre only','97.78%','121'],['Distinct-window mean','97.91%','114']],
    lines=['33 errors corrected; 26 new errors introduced.',
           'At 3,755 accepted files: stability had 12 errors; each margin control had 3.'],
    source='Full development study, December 9, 2026',
    notes='Development data selected the checkpoint, so this is exploratory evidence. Genuine speech falsely flagged Fake increased from 47 to 50 despite the small net improvement.')
add('External averaging gave no clear improvement',
    'Wav2Vec2 on the complete published 1,000-clip subset',headers=['Input','Accuracy','Errors','AUC'],rows=[
        ['Centre only',pct(W['center']['accepted_accuracy']),W['center']['errors'],f"{W['center']['all_scores_roc_auc']:.4f}"],
        ['Distinct-window mean',pct(W['mean']['accepted_accuracy']),W['mean']['errors'],f"{W['mean']['all_scores_roc_auc']:.4f}"]],
    lines=[f"Balanced-error difference: {W['mean_minus_center_balanced_error']*100:+.2f} percentage points.",
           f'Paired speaker-cluster 95% interval: {CI[0]*100:+.2f} to {CI[1]*100:+.2f} points.'],
    source='Locked external experiment; 2,000 speaker-cluster resamples',
    notes='The interval includes zero. One seed and a fixed checkpoint limit the uncertainty estimate. Do not claim that a 0.2-point accuracy difference proves a useful gain.')
add('Agreement still admitted many incorrect predictions',
    'External Wav2Vec2 review at equal accepted counts',headers=['Policy','Accepted','Errors','Accepted error'],rows=[
        ['Window stability',S['accepted'],S['errors'],pct(S['accepted_error'])],
        ['Centre-score margin',MC['accepted'],MC['errors'],pct(MC['accepted_error'])],
        ['Mean-score margin',MM['accepted'],MM['errors'],pct(MM['accepted_error'])]],
    lines=[f'Automatic coverage: {pct(S["coverage"])}. Referred files are not assumed correct.'],
    source='External stability cutoff 0.2 and label-free matched-count controls',
    notes='The simple controls make fewer errors at the same accepted count. Cohort-ranked thresholds depend on the test score distribution; development-fixed threshold results are in the paper and evidence.')
add('More views increased processing cost',
    'Warm batch-one GPU decoding, preprocessing and inference',headers=['Model','Centre mean ms','Multiple-window mean ms'],rows=[
        ['Wav2Vec2',f"{W['latency']['center_ms']['mean_ms']:.2f}",f"{W['latency']['multi_ms']['mean_ms']:.2f}"],
        ['CNN',f"{C['latency']['center_ms']['mean_ms']:.2f}",f"{C['latency']['multi_ms']['mean_ms']:.2f}"]],
    lines=[f"{W['fewer_than_two_unique_windows']} of 1,000 external clips had fewer than two distinct windows.",
           'GPU timings exclude initial model loading and upload.'],
    source='External per-record timings; RTX 3050 Laptop GPU',
    notes='The web application currently runs on CPU, so its elapsed request time differs. Short recordings reduce available temporal evidence and can reduce automatic coverage.')
add('Live demonstration: inspect the window scores',
    'Use the saved checkpoints without retraining',
    ['Open http://127.0.0.1:8000/ after starting the local demo.',
     'Choose Wav2Vec2 and Start, center and end.',
     'Upload the supplied Real, Fake and review examples.',
     'Explain an incorrect result openly if it occurs.'],
    source='Django application and deterministic demonstration selection',
    notes='Allow about two minutes. Show a dataset label separately from the model label. Human review needed is a referral flag, not a human decision.')
add('The completed study measures a generalisation limit',
    'The evidence does not support a reliable authenticity claim',
    ['Temporal averaging gave a small, uncertain accuracy change.',
     'The tested stability rule did not beat the simple controls.',
     'Use the web prototype as a research demonstration.',
     'English-only evidence does not validate Dari or Pashto.'],
    source='Development and external results, with stated limitations',
    notes='This is the supported conclusion. Negative results are part of the study. Publication acceptance and novelty remain subject to review, rather than guaranteed by having a working website.')
add('References and reproducible evidence',
    'Full bibliography and per-record predictions accompany the report',
    ['Baevski et al. (2020), wav2vec 2.0.',
     'Müller et al. (2022), Does Audio Deepfake Detection Generalize?',
     'Ciobanu et al. (2026), XMAD-Bench.',
     'Modulate, pinned 1,000-clip In-the-Wild subset.',
     'Local locked protocol, audio audit and complete prediction CSV files.'],
    source='Research manuscript: 15-paper bibliography plus external data provenance',
    notes='Primary links: https://www.isca-archive.org/interspeech_2022/muller22_interspeech.html ; https://aclanthology.org/2026.findings-eacl.162/ ; https://huggingface.co/datasets/modulate/svd-eval-in-the-wild . Exact repository revision is in the locked protocol.')

# HTML is a locally editable, self-contained alternative to unavailable native slide tooling.
parts=[]
for i,s in enumerate(slides):
    body=''
    if s['headers']:
        body='<table><thead><tr>'+''.join('<th>'+html.escape(str(h))+'</th>' for h in s['headers'])+'</tr></thead><tbody>'
        body+=''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in row)+'</tr>' for row in s['rows'])+'</tbody></table>'
    body+=''.join('<p>'+html.escape(line)+'</p>' for line in s['lines'])
    source='<div class="source">'+html.escape(s['source'])+'</div>' if s['source'] else ''
    notes='<aside class="notes">'+html.escape(s['notes'])+'</aside>'
    parts.append(f'<section class="slide {"cover" if i==0 else ""}" id="slide-{i+1}"><h1>{html.escape(s["title"])}</h1><h2>{html.escape(s["subtitle"])}</h2><div class="content">{body}</div>{source}<footer>{i+1} / {len(slides)}</footer>{notes}</section>')
css='''*{box-sizing:border-box}body{margin:0;background:#dce4e9;color:#163647;font-family:Arial,sans-serif}.slide{width:1280px;height:720px;background:#f7f9fb;margin:24px auto;padding:44px 56px;position:relative;page-break-after:always;overflow:hidden}h1{font-size:43px;line-height:1.1;margin:0 0 12px;font-weight:700}h2{font-size:25px;font-weight:400;color:#137b72;margin:0 0 30px}.content p{font-size:28px;line-height:1.3;margin:20px 0}.cover h1{font-size:59px;max-width:1150px;line-height:1.1;margin-top:18px}.cover h2{margin-top:20px;margin-bottom:35px}.cover .content p{font-size:24px;margin:12px 0}.source{position:absolute;left:56px;bottom:32px;max-width:1110px;font-size:14px;color:#526879}footer{position:absolute;right:40px;bottom:30px;font-size:14px;color:#526879}table{border-collapse:collapse;width:100%;font-size:25px;margin:20px 0 28px}th,td{padding:14px 16px;border-bottom:1px solid #ccd6dd;text-align:left}th{background:#e8eeef;font-size:24px}td:not(:first-child){text-align:right}.notes{display:none}body.show-notes .notes{display:block;position:absolute;bottom:65px;left:56px;right:56px;background:white;border:1px solid #aaa;padding:14px;font-size:17px}body.present .slide{display:none;margin:0 auto}body.present .slide.active{display:block}@media print{body{background:white}.slide{margin:0} .notes{display:none!important}@page{size:1280px 720px;margin:0}}'''
js="""let current=0;const slides=[...document.querySelectorAll('.slide')];function show(i){current=Math.max(0,Math.min(slides.length-1,i));slides.forEach((s,n)=>s.classList.toggle('active',n===current));}document.addEventListener('keydown',e=>{if(e.key==='ArrowRight'||e.key==='PageDown'){document.body.classList.add('present');show(current+1)}if(e.key==='ArrowLeft'||e.key==='PageUp'){document.body.classList.add('present');show(current-1)}if(e.key.toLowerCase()==='n')document.body.classList.toggle('show-notes');if(e.key==='Escape')document.body.classList.remove('present')});show(0);"""
(OUT/'VoiceCheck_Final_Presentation.html').write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=1280"><title>VoiceCheck final presentation</title><style>'+css+'</style></head><body>'+''.join(parts)+'<script>'+js+'</script></body></html>',encoding='utf-8')

# Native text and table PDF, preserving complete numbers and readable type.
pdfmetrics.registerFont(TTFont('ArialLocal','C:/Windows/Fonts/arial.ttf'))
pdfmetrics.registerFont(TTFont('ArialLocalBold','C:/Windows/Fonts/arialbd.ttf'))
navy=HexColor('#163647');teal=HexColor('#137b72');muted=HexColor('#526879')
c=Canvas(str(OUT/'VoiceCheck_Final_Presentation.pdf'),pagesize=(960,540))
c.setTitle('VoiceCheck Final Presentation');c.setAuthor('Mesbahuddin Noori')
def paragraph(text,x,y,width,size=20,color=navy,bold=False,leading=None):
    st=ParagraphStyle('slide',fontName='ArialLocalBold' if bold else 'ArialLocal',fontSize=size,leading=leading or size*1.2,textColor=color)
    p=Paragraph(escape(str(text)),st);_,h=p.wrap(width,1000);p.drawOn(c,x,y-h);return h
for i,s in enumerate(slides):
    c.setFillColor(HexColor('#f7f9fb'));c.rect(0,0,960,540,stroke=0,fill=1)
    y=505
    y-=paragraph(s['title'],42,y,876,34 if i==0 else 30,bold=True)+10
    y-=paragraph(s['subtitle'],42,y,876,18,teal)+24
    if s['headers']:
        cols=len(s['headers']);width=876/cols
        if cols>=3: widths=[width*1.35]+[(876-width*1.35)/(cols-1)]*(cols-1)
        else:widths=[438,438]
        st=ParagraphStyle('cell',fontName='ArialLocal',fontSize=17,leading=20,textColor=navy)
        hs=ParagraphStyle('head',parent=st,fontName='ArialLocalBold',fontSize=17)
        values=[[Paragraph(escape(str(v)),hs) for v in s['headers']]]+[[Paragraph(escape(str(v)),st) for v in row] for row in s['rows']]
        t=Table(values,colWidths=widths)
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),HexColor('#e8eeef')),('LINEBELOW',(0,0),(-1,-1),.5,HexColor('#ccd6dd')),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),9),('BOTTOMPADDING',(0,0),(-1,-1),9)]))
        _,height=t.wrap(876,500);y-=height;t.drawOn(c,42,y);y-=20
    for line in s['lines']:
        size=18 if s['headers'] else 20 if i else 18
        y-=paragraph(line,42,y,876,size)+15
    if y<60:raise ValueError(f'Slide {i+1} overflows: content ends at {y}')
    if s['source']:paragraph(s['source'],42,33,810,9,muted)
    c.setFont('ArialLocal',10);c.setFillColor(muted);c.drawRightString(920,22,f'{i+1} / {len(slides)}')
    c.showPage()
c.save()
(OUT/'presentation_content.json').write_text(json.dumps(slides,indent=2,ensure_ascii=False),encoding='utf-8')
print('Created',len(slides),'slides in HTML and PDF; all native PDF content fits.')
