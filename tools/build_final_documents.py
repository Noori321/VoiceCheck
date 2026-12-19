"""Build final manuscript, updated course report and speaking guide from real results.

Requires completed external scoring and analysis; never inserts simulated results.
"""
import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tmp/doc_deps'))
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
SKILL=Path('C:/Users/Admin2/.codex/plugins/cache/openai-primary-runtime/documents/26.1209.11451/skills/documents')
sys.path.insert(0,str(SKILL/'scripts'))
from insert_note import insert_note

OUT=ROOT/'output/final_20261210';OUT.mkdir(parents=True,exist_ok=True)
EXT=ROOT/'artifacts/external_itw_20261210/evaluation'
external=json.loads((EXT/'analysis.json').read_text())
development=json.loads((ROOT/'artifacts/research/window_dev_full_20261209/analysis.json').read_text())
web=json.loads((EXT/'website_policy.json').read_text())
audit=json.loads((EXT.parent/'audit_summary.json').read_text())
locked=json.loads((EXT.parent/'locked_protocol.json').read_text())
declarations=json.loads((ROOT/'artifacts/research/author_declarations_20261210.json').read_text())
catalog={p['id']:p for p in json.loads((ROOT/'output/literature_review/papers_catalog.json').read_text())}
with (ROOT/'output/submission/evidence/final_metrics.csv').open(newline='') as f:original=list(csv.DictReader(f))
W=external['models']['transfer']; C=external['models']['cnn']; D=development['models']['transfer']
N=W['recordings']; CI=W['paired_bootstrap'][0]['mean_minus_center_balanced_error_95_percentile_interval']
TITLE='Does Temporal Window Aggregation Improve AI-Generated Speech Detection?'
SUBTITLE='An Evaluation of Accuracy, Review Coverage, and Computational Cost'

def pct(value,decimals=2):return 'undefined' if value is None else f'{100*value:.{decimals}f}%'
def policy(model,name,cutoff=None):
    return next(p for p in external['models'][model]['policies'] if p['policy']==name and (cutoff is None or p['cutoff']==cutoff))
S=policy('transfer','stability',.2)
MC=policy('transfer','matched_margin_center_score',.2)
MM=policy('transfer','matched_margin_mean_score',.2)

def document():
    d=Document(); s=d.sections[0]
    s.page_width=Inches(8.2677);s.page_height=Inches(11.6929)
    s.top_margin=s.bottom_margin=Inches(.85);s.left_margin=s.right_margin=Inches(.9)
    for name in ['Normal','Title','Subtitle','Heading 1','Heading 2','Footer','Caption']:
        st=d.styles[name];st.font.name='Times New Roman';st.font.color.rgb=RGBColor(0,0,0)
        f=st.element.get_or_add_rPr().get_or_add_rFonts()
        for k in ['ascii','hAnsi','cs','eastAsia']:f.set(qn('w:'+k),'Times New Roman')
        for k in ['asciiTheme','hAnsiTheme','cstheme','eastAsiaTheme']:f.attrib.pop(qn('w:'+k),None)
    d.styles['Normal'].font.size=Pt(12)
    d.styles['Normal'].paragraph_format.line_spacing=1.1
    d.styles['Normal'].paragraph_format.space_after=Pt(6)
    for name,size in [('Title',18),('Heading 1',14),('Heading 2',12)]:
        d.styles[name].font.size=Pt(size);d.styles[name].font.bold=True
        d.styles[name].paragraph_format.keep_with_next=True
    for b in d.styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):b.set(qn('w:val'),'nil')
    for name in ['Footnote Text','Footnote Reference']:
        if name not in d.styles:d.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH if name.endswith('Text') else WD_STYLE_TYPE.CHARACTER)
        d.styles[name].font.name='Times New Roman';d.styles[name].font.size=Pt(9)
        if name.endswith('Text'):
            d.styles[name].paragraph_format.line_spacing=1;d.styles[name].paragraph_format.space_after=Pt(2)
    p=d.sections[0].footer.paragraphs[0];p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    n=OxmlElement('w:fldSimple');n.set(qn('w:instr'),'PAGE');p._p.append(n)
    d.core_properties.author='Mesbahuddin Noori';d.core_properties.title=TITLE
    return d

def para(d,text,style=None):
    p=d.add_paragraph(text,style);p.paragraph_format.widow_control=True;return p
def heading(d,text,level=1):return d.add_heading(text,level)
def table(d,headers,rows,widths=None,size=10):
    t=d.add_table(rows=1,cols=len(headers));t.autofit=False
    if widths:
        for c,w in zip(t.columns,widths):c.width=Inches(w)
    for c,v in zip(t.rows[0].cells,headers):c.text=str(v)
    for row in rows:
        for c,v in zip(t.add_row().cells,row):c.text=str(v)
    for i,row in enumerate(t.rows):
        tr=row._tr.get_or_add_trPr();tr.append(OxmlElement('w:cantSplit'))
        if i==0:tr.append(OxmlElement('w:tblHeader'))
        if widths:
            for c,w in zip(row.cells,widths):c.width=Inches(w)
        for c in row.cells:
            pr=c._tc.get_or_add_tcPr();bd=OxmlElement('w:tcBorders')
            for edge in ['top','bottom','left','right']:
                b=OxmlElement('w:'+edge)
                for k,v in [('val','single'),('sz','4'),('color','D9D9D9')]:b.set(qn('w:'+k),v)
                bd.append(b)
            pr.append(bd)
            if i==0:
                sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'EFEFEF');pr.append(sh)
            for p in c.paragraphs:
                p.paragraph_format.space_before=Pt(3);p.paragraph_format.space_after=Pt(3);p.paragraph_format.line_spacing=1
                p.paragraph_format.keep_with_next=True
                for r in p.runs:r.font.name='Times New Roman';r.font.size=Pt(size);r.bold=i==0
    gap=d.add_paragraph();gap.paragraph_format.space_after=Pt(0);gap.paragraph_format.keep_with_next=True
    return t

def hyperlink(p,label,url):
    rid=p.part.relate_to(url,RT.HYPERLINK,is_external=True)
    h=OxmlElement('w:hyperlink');h.set(qn('r:id'),rid)
    r=OxmlElement('w:r');pr=OxmlElement('w:rPr');color=OxmlElement('w:color');color.set(qn('w:val'),'174A7E');pr.append(color)
    r.append(pr);t=OxmlElement('w:t');t.text=label;r.append(t);h.append(r);p._p.append(h)

def result_table(d,results):
    rows=[]
    for model,title in [('transfer','Wav2Vec2'),('cnn','CNN')]:
        for key,label in [('center','Centre'),('mean','Mean')]:
            m=results['models'][model][key]
            rows.append([title,label,pct(m['accepted_accuracy']),pct(m['precision_fake']),pct(m['recall_fake']),pct(m['f1_fake']),f"{m['all_scores_roc_auc']:.4f}"])
    table(d,['Model','Input','Accuracy','Precision','Recall','Fake F1','AUC'],rows,[.9,.7,1,.95,.95,.95,.95],size=9.5)

def review_table(d):
    rows=[]
    for name,label in [('stability','Window stability'),('matched_margin_center_score','Centre margin, matched count'),
                       ('matched_margin_mean_score','Mean margin, matched count'),
                       ('dev_fixed_margin_center_score','Centre margin, dev-fixed threshold'),
                       ('dev_fixed_margin_mean_score','Mean margin, dev-fixed threshold')]:
        p=policy('transfer',name,.2 if name in ['stability','matched_margin_center_score','matched_margin_mean_score'] else None)
        rows.append([label,p['accepted'],pct(p['coverage']),p['errors'],pct(p['accepted_error'])])
    table(d,['Review policy','Accepted','Coverage','Errors','Accepted error'],rows,[2.6,.8,1,.65,1.35],size=9.5)

def manuscript():
    d=document();notes=[]
    def cite(p,identities):
        for index,identity in enumerate(identities):
            if index:
                comma=p.add_run(',');comma.font.superscript=True
            r=catalog[identity];marker=f'[[CITE_{len(notes)+1}]]';p.add_run(marker)
            authors=r['authors'] if len(r['authors'])<115 else r['authors'].split(',')[0]+' et al.'
            notes.append((marker,f'{authors}, "{r["title"]}," {r["venue"]} ({r["year"]}).',r['title'],r['url']))
    p=para(d,TITLE,'Title');p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p=para(d,SUBTITLE);p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p=para(d,'Mesbahuddin Noori\nDepartment of Artificial Intelligence\nAfghan International Islamic University');p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    heading(d,'Abstract')
    direction='reduced' if W['mean_minus_center_balanced_error']<0 else 'increased' if W['mean_minus_center_balanced_error']>0 else 'did not change'
    para(d,f'Audio deepfake detectors may give different predictions for different parts of the same recording. This study examines whether combining temporal windows improves detection and whether temporal stability provides a useful basis for requesting human review. A log-mel CNN and a frozen Wav2Vec2 feature extractor with a trained classification head were trained on 69,550 English XMAD-Bench recordings. After a pilot and a 5,450-recording development analysis, the model checkpoints and evaluation rules were fixed before scoring an external, published In-the-Wild subset of {N:,} recordings from {W["speakers"]} speaker identities. The primary comparison uses the mean score of distinct start, centre and end windows against the centre score alone, with a fixed decision threshold of 0.5. On the external subset, Wav2Vec2 accuracy was {pct(W["center"]["accepted_accuracy"])} for the centre window and {pct(W["mean"]["accepted_accuracy"])} for the window mean. Averaging {direction} balanced error by {abs(W["mean_minus_center_balanced_error"])*100:.2f} percentage points; the paired speaker-cluster 95% interval for mean-minus-centre error was [{CI[0]*100:.2f}, {CI[1]*100:.2f}] points. The stability rule accepted {S["accepted"]} recordings with {S["errors"]} errors, while centre-margin and mean-margin controls at the same count had {MC["errors"]} and {MM["errors"]} errors. The results characterise a conditional trade-off between detection error, coverage and computational cost. They do not establish reliable authentication of arbitrary speech.')
    para(d,'Keywords: audio deepfake detection; Wav2Vec2; temporal windows; selective prediction; cross-domain evaluation')
    heading(d,'1. Introduction')
    p=para(d,'Speech synthesis makes the authenticity of an uploaded recording a practical security question. A binary detector can help a reviewer, but a false Fake label can harm a genuine speaker. Reporting only average accuracy hides the different consequences of falsely flagging human speech and accepting generated speech. Previous work already documents substantial degradation when detectors move beyond the conditions represented in their training data.')
    cite(p,['P10','P13'])
    para(d,'A second issue concerns the portion of a recording that reaches the model. A fixed four-second centre window provides a reproducible baseline but ignores material at the beginning and end. Averaging several window scores can change the raw label. Agreement between windows may also seem to provide a reason to trust an automatic prediction. That intuition requires a control: highly confident but incorrect predictions may agree across every window.')
    para(d,'This study asks two questions. First, does averaging distinct temporal windows reduce balanced classification error for a fixed detector? Second, does temporal stability select fewer errors than score-margin rules at comparable automatic coverage? Wav2Vec2 is the primary model and the CNN provides a secondary comparison. We preserve the original checkpoints, use the same preprocessing across conditions and separate previously inspected development results from an external evaluation recorded before external model scoring.')
    para(d,'The contribution is a reproducible evaluation of these choices under explicit coverage and cost accounting. We do not introduce temporal averaging, pretrained speech classification or abstention as new techniques. The empirical value lies in testing whether a seemingly useful stability signal adds value beyond simpler controls, including when results fail to support that intuition.')
    heading(d,'2. Related Work')
    p=para(d,'ASVspoof 2019 established logical- and physical-access anti-spoofing protocols. The ASVspoof 2021 analysis and the ASVspoof 5 overview and results examine broader transmission, attack and evaluation conditions. These benchmarks provide important evidence about specific threat models, but their reported scores cannot be directly compared with accuracy from a different corpus or preprocessing pipeline.')
    cite(p,['P01','P11','P12','P14'])
    p=para(d,'WaveFake studies speech from multiple generators and reports generation-related spectral differences and detector trade-offs. FakeAVCeleb provides manipulated audio/video combinations, illustrating why an audio label must be distinguished from a video-level manipulation label. The present study focuses on standalone speech and does not use visual evidence.')
    cite(p,['P04','P05'])
    p=para(d,'RawNet2 learns directly from waveforms, whereas AASIST combines spectral and temporal evidence through graph attention. RawBoost addresses nuisance variation through waveform augmentation. These methods show that architecture, representation and training augmentation are established research directions. They are related work here, rather than models or augmentations implemented in the reported experiment.')
    cite(p,['P03','P06','P07'])
    p=para(d,'Wav2Vec2 learns contextual speech representations through self-supervised pretraining. Subsequent work has adapted Wav2Vec2 to anti-spoofing with augmentation and fine-tuning, and has used contextual representations with downstream classifiers. Parameter-efficient meta-learning with low-rank adapters is another adaptation route. Our frozen last-layer feature extractor and small head are a simpler downstream configuration, not a claim to originate pretrained audio deepfake detection.')
    cite(p,['P02','P08','P09','P15'])
    para(d,'The closest methodological concern is fair comparison under source shift. Müller and colleagues evaluate generalisation to In-the-Wild recordings, and XMAD-Bench separates in-domain and cross-domain conditions. Our question is narrower: for two fixed XMAD-trained checkpoints, what changes when window aggregation and review rules are applied? We focus on the incremental value of temporal stability under fixed preprocessing and explicit score-margin controls.')
    heading(d,'3. Materials and Methods')
    heading(d,'3.1 English XMAD-Bench data and training',2)
    para(d,'The English extraction contains 136,058 recordings. The released CommonVoice training partition was divided by speaker into training and development sets with seed 42. The released CommonVoice validation data were retained as an in-domain test, and the English M-AILABS partition as a cross-domain test. Training used 69,550 recordings, development 5,450, the in-domain test 21,368 and the cross-domain test 39,690. Each is class-balanced. Metadata speaker counts are 796, 89, 222 and 3, respectively. The small cross-domain speaker count limits generalisation conclusions.')
    para(d,'An audit checked split membership, valid audio and exact preprocessed centre-input hashes. No cross-split speaker-identifier, source-pair or path overlap, or exact centre-input duplicates, were recorded. Anonymous speaker identifiers are not verified real-world identity mappings. These checks do not rule out transformed audio, related source segments or exposure during backbone pretraining.')
    para(d,'Both models use mono audio resampled to 16 kHz and four-second inputs. Longer recordings use a centre crop during training and baseline evaluation; shorter recordings repeat to 64,000 samples. The CNN operates on 64-band log-mel features and has three convolution blocks of 16, 32 and 64 channels, global pooling, dropout and a two-class output. The Wav2Vec2 BASE backbone remains frozen. Concatenated final-layer temporal means and standard deviations form a 1,536-dimensional vector for a layer-normalised classifier with a 128-unit hidden layer, ReLU, dropout and two outputs.')
    para(d,'The completed run uses seed 42 and an NVIDIA RTX 3050 Laptop GPU with 4 GB memory. The CNN ran for seven epochs and selected epoch two; the transfer classifier ran for ten epochs and selected epoch five. Development macro F1 selected the saved checkpoints. No retraining, backbone fine-tuning or calibration took place in the temporal-window study.')
    heading(d,'3.2 External evaluation cohort and overlap audit',2)
    para(d,f'The external cohort is the entire Modulate release of a balanced In-the-Wild subset: 1,000 clips, 500 bonafide and 500 spoof, selected upstream with seed 0 and packaged as 16 kHz mono WAV. Repository revision {locked["revision"]} and the source manifest hash were recorded before audio acquisition and external prediction. The source paper describes the broader In-the-Wild benchmark; our results apply only to this released subset and are not full-benchmark scores.')
    para(d,f'After the predeclared validation and overlap rules, {audit["eligible_recordings"]} recordings from {audit["speakers"]} metadata speakers were eligible and {len(audit["excluded"])} were excluded. All external start, centre and end input hashes were compared against {audit["xmad_reference_input_hashes"]:,} cached XMAD centre-input hashes. Within-external identical centre-input groups numbered {len(audit["within_external_identical_center_groups"])}. The audit and every exclusion are retained. We could not map public-figure names to anonymous CommonVoice identities, so verified identity disjointness is not claimed.')
    para(d,'Data source: https://huggingface.co/datasets/modulate/svd-eval-in-the-wild. The upstream subset fixes its own sampling and class balance. This provides an external source comparison for the present checkpoints but cannot estimate deployment class prevalence or establish absence of pretraining contamination.')
    heading(d,'3.3 Window scores and review policies',2)
    para(d,'For each recording, the start, centre and end four-second waveforms are extracted using the same resampling and repetition convention. Exact waveform duplicates contribute one score. With unique scores s1,...,sk, the aggregated Fake score is their arithmetic mean. The raw prediction is Fake when the selected score is at least 0.5. Overlapping but non-identical windows remain correlated; k is not a count of independent observations. The scores are uncalibrated.')
    para(d,'The primary research stability rule accepts automatically when k is at least two, all window labels agree, and the maximum minus minimum Fake score is at most 0.2. The previously recorded sensitivity cutoffs are 0, 0.05, 0.1, 0.2 and 1.0. Short recordings with no distinct windows lose automatic coverage rather than receiving artificial agreement votes.')
    para(d,'Two score-margin controls rank recordings by the absolute distance of the centre score or mean score from 0.5. The cohort-ranked analysis accepts the same number as the stability rule without using ground-truth labels, with score ties resolved by an ID hash. Its threshold depends on the cohort and is not a fixed deployment policy. We therefore also use margin thresholds computed from the development scores before external scoring, targeting the development stability rule\'s accepted count. These fixed thresholds remain unchanged on the external cohort.')
    para(d,'The research centre loader rejects an invalid or silent centre crop, whereas the original start/end research loader retains silent edge crops. The website uses its shared validated-window loader, excludes silent crops and additionally requests review for a combined score in the 40%-60% display band. A separate website-policy replay accounts for those differences. Human review denotes a referral flag, not an observed corrected label.')
    heading(d,'3.4 Outcomes, uncertainty and computation',2)
    para(d,'The primary outcome is balanced error rate, one half of the sum of the Real false-positive rate and Fake false-negative rate. We report mean-minus-centre balanced error; negative values favour averaging. Accuracy, Fake precision, recall and F1, macro F1, ROC AUC and confusion matrices provide complementary views. Review analyses report accepted error, accepted coverage and class-specific referral rates. A rejected or referred recording is not counted as a correct classification. Conditional error is undefined if no recording is accepted; AUC uses all eligible recordings.')
    para(d,'Paired percentile bootstrap intervals use 2,000 resamples of speaker clusters with seed 42, keeping both methods\' predictions together. Intervals describe sampling uncertainty conditional on the selected checkpoint. They omit training-seed variability, and speaker metadata cannot eliminate all source dependence. The external design was locally timestamped before prediction, after development results had been examined. It is not an independently registered preregistration.')
    para(d,'Latency measurements use warmed, sequential, batch-one execution on the same laptop GPU. Timers include decoding, preprocessing, model forward execution and score retrieval, with CUDA synchronisation. Model loading and upload are excluded. Duplicate views reuse their scores. The multi-window timer includes the centre work and additional views, so it must not be interpreted as an isolated forward-only benchmark or Django CPU response time.')
    heading(d,'4. Results')
    heading(d,'4.1 Original held-out and development results',2)
    para(d,'The originally evaluated centre-window CNN reaches 99.94% accuracy on the in-domain test and 52.89% on the cross-domain test. Wav2Vec2 reaches 96.93% and 68.66%, respectively. Cross-domain AUC is 0.4423 for CNN and 0.7598 for Wav2Vec2. These results were inspected before the temporal study and are contextual evidence, not an untouched test of its design.')
    para(d,'On 5,450 development recordings, Wav2Vec2 errors change from 121 to 114 after averaging, an accuracy change from 97.78% to 97.91%. It corrects 33 errors and introduces 26, with genuine speech falsely flagged Fake increasing from 47 to 50. The development speaker-cluster interval includes zero. Stability at cutoff 0.2 accepts 3,755 recordings with 12 errors; both matched-count margin controls have three errors. CNN has one error in either window condition. These findings motivated keeping simpler controls in the locked external evaluation, without altering the chosen checkpoints.')
    heading(d,'4.2 External raw classification',2)
    result_table(d,external)
    para(d,f'Table 1. External subset results, {N:,} eligible recordings. Fake is the positive class. Every method uses all eligible recordings; these accuracies are not accepted-only scores.')
    para(d,f'For Wav2Vec2, averaging corrects {W["corrected_errors"]} centre errors and introduces {W["introduced_errors"]} new errors. Mean-minus-centre balanced error is {W["mean_minus_center_balanced_error"]*100:+.3f} percentage points, with a paired speaker-cluster 95% interval of [{CI[0]*100:+.3f}, {CI[1]*100:+.3f}] points. The corresponding CNN balanced-error difference is {C["mean_minus_center_balanced_error"]*100:+.3f} points. These are results for the fixed external subset, rather than claims about all unseen speech.')
    rows=[]
    for key,label in [('center','Centre'),('mean','Window mean')]:
        cm=W[key]['accepted_confusion_matrix']
        for i,actual in enumerate(['Real','Fake']):rows.append([label,actual,cm[i][0],cm[i][1]])
    table(d,['Wav2Vec2 input','Actual class','Predicted Real','Predicted Fake'],rows,[1.7,1.2,1.7,1.9])
    para(d,'Table 2. External Wav2Vec2 confusion counts. Real-to-Fake errors are false accusations of synthetic speech; Fake-to-Real errors are missed deepfakes.')
    heading(d,'4.3 Coverage and review selection',2)
    review_table(d)
    para(d,f'Table 3. External Wav2Vec2 review selection. Stability uses cutoff 0.2. Matched-count controls share its accepted count; development-fixed controls can have different external coverage. Stability Real and Fake referral rates are {pct(S["real_review_rate"])} and {pct(S["fake_review_rate"])}. All-recording AUC is not an accepted-only metric.')
    wr=web['models']['transfer']['website_automatic']
    para(d,f'The website-policy replay accepts {wr["accepted"]} recordings ({pct(wr["coverage"])}) with {wr["errors"]} errors among the accepted records. It refers {N-wr["accepted"]} for human review. Its accepted accuracy of {pct(wr["accepted_accuracy"])} does not include assumed human corrections. There are {web["validation_rejected"]} website validation rejections. Replay uses the saved GPU window scores; CPU arithmetic can differ slightly and no website latency is inferred from replay.')
    heading(d,'4.4 Duration and latency',2)
    duration=[]
    for r in W['duration_groups']:
        if 'center' not in r:continue
        duration.append([r['group'].replace('_',' '),r['center']['recordings'],pct(r['center']['accepted_accuracy']),pct(r['mean']['accepted_accuracy']),pct(r['stability_02']['coverage'])])
    table(d,['Duration group','Count','Centre acc.','Mean acc.','Stability coverage'],duration,[2.25,.65,1,1,1.6],size=9.5)
    para(d,f'Table 4. External Wav2Vec2 duration groups. The cohort has {W["fewer_than_two_unique_windows"]} recordings without two distinct views. Duration groups are descriptive and can differ in class and speaker composition.')
    latency=[]
    for model,title in [('transfer','Wav2Vec2'),('cnn','CNN')]:
        for key,label in [('center_ms','Centre'),('multi_ms','Multiple windows')]:
            m=external['models'][model]['latency'][key]
            latency.append([title,label,f'{m["mean_ms"]:.2f}',f'{m["p95_ms"]:.2f}'])
    table(d,['Model','Input','Mean ms','95th percentile ms'],latency,[1.2,2.3,1.3,1.7])
    para(d,'Table 5. Warm GPU decoding-plus-inference times; model loading and upload excluded. These measurements describe the particular run and do not constitute a controlled hardware-independent speed comparison.')
    heading(d,'5. Discussion')
    para(d,'The development findings illustrate why raw improvement and useful selection should be separated. Averaging can repair one recording while creating a new error on another. Agreement across windows can also be shared, systematic error. Comparing only the stability rule against the unfiltered classifier would credit the rule for rejecting difficult inputs without asking whether a cheaper score signal could select a better subset.')
    if S['accepted_error'] is not None and MM['accepted_error'] is not None:
        comparison='higher' if S['accepted_error']>MM['accepted_error'] else 'lower' if S['accepted_error']<MM['accepted_error'] else 'the same'
        para(d,f'On the external cohort, stability has {comparison} accepted error than mean-margin selection at the matched count: {pct(S["accepted_error"])} versus {pct(MM["accepted_error"])}. That comparison isolates the operational selection question at equal coverage, but cohort ranking still uses the evaluation score distribution. The development-fixed thresholds provide the complementary deployment-style test and may change coverage under shift. Neither result should be generalised beyond the evaluated models and cohort without further evidence.')
    else:
        para(d,'At least one review policy accepts no external recordings, so its accepted error is undefined. Zero automatic errors in this situation is not evidence of accurate automatic classification. The coverage loss is itself a practical failure to answer the user\'s request automatically.')
    para(d,'The observed cost and duration dependence matter for a web prototype. A short recording cannot supply distinct four-second start and end inputs. More views also require additional decoding and model execution. The preferred operating policy therefore depends on false-alarm costs and the availability of human review, not on the number of windows alone. This study does not estimate those downstream costs or human reviewer accuracy.')
    para(d,'A very high in-domain CNN score together with weaker external performance is compatible with learning dataset-specific cues. The experiment does not identify a causal shortcut, prove which acoustic cue the network uses or demonstrate a remedy. The frozen Wav2Vec2 model has a different pretraining history and model capacity, so the two-model comparison cannot attribute every performance difference solely to transfer learning.')
    heading(d,'6. Limitations and Responsible Use')
    para(d,'The external analysis covers one published, balanced subset rather than all In-the-Wild recordings or modern speech generators. Sampling is upstream and speaker labels refer to public figures. We cannot verify identity disjointness from anonymous XMAD speakers or exclude backbone pretraining contamination. Exact-input hashes do not detect every transformed or partial duplicate. The original XMAD cross-domain set has only three speaker identifiers, and the temporal study uses one fixed training seed. Confidence intervals omit training and dataset-selection uncertainty.')
    para(d,'The study is English-only. Results do not establish detection for Dari, Pashto, noisy telephone messages or new recording devices. Uncalibrated softmax scores are not probabilities that an answer is correct. Referral decisions merely request further assessment and do not establish forensic authenticity. A public deployment would need more rigorous privacy, calibration, security and operational validation than this local course prototype.')
    para(d,'No new participant recordings were collected for the external experiment. The prototype processes a user upload for a request and does not deliberately retain it as a project recording. Temporary upload storage can still occur. Users should have permission to analyse a recording, and model outputs should not be the sole basis for allegations or consequential decisions about a speaker.')
    heading(d,'7. Conclusion')
    supports=CI[1]<0
    para(d,f'For the fixed external cohort, Wav2Vec2 accuracy changes from {pct(W["center"]["accepted_accuracy"])} with the centre input to {pct(W["mean"]["accepted_accuracy"])} with distinct-window averaging. '+('The speaker-cluster interval supports a lower balanced error within this evaluated cohort.' if supports else 'The speaker-cluster interval does not establish a clear reduction in balanced error.')+f' Review coverage and error must be reported together: the stability policy accepts {pct(S["coverage"])} of recordings and has {pct(S["accepted_error"])} accepted error. The locked comparisons against simple margin rules and the measured processing cost determine the value of aggregation more directly than agreement alone. The resulting evidence characterises the limitations of the tested temporal policies and supports further validation before their use on unfamiliar recordings.')
    heading(d,'Declarations')
    para(d,'Funding: This project received no external funding. Competing interests: The author declares no related competing interest.')
    para(d,'Author responsibility: Mesbahuddin Noori is responsible for the project submission and interpretation of the results. Course lecturer: Abdulmalik Mohammed.')
    para(d,'Data and code availability: The submission package includes model checkpoints, source code, locked protocols, audit summaries and per-recording prediction evidence. External audio is not redistributed. XMAD-Bench and the pinned Modulate In-the-Wild subset remain available from their respective source repositories. The subset card states CC BY-SA 4.0, while the original Fraunhofer webpage states CC BY-NC 4.0; users should check the upstream terms. No claim of relicensing is made.')
    p=para(d,'External dataset and original benchmark: ');hyperlink(p,'Pinned subset repository','https://huggingface.co/datasets/modulate/svd-eval-in-the-wild/tree/'+locked['revision']);p.add_run('; ');hyperlink(p,'Original dataset page','https://deepfake-demo.aisec.fraunhofer.de/in_the_wild')
    heading(d,'References')
    for r in catalog.values():
        p=para(d,f'{r["authors"]}. "{r["title"]}." {r["venue"]} ({r["year"]}). ')
        for run in p.runs:run.font.size=Pt(10)
        hyperlink(p,'Source',r['url'])
    work=ROOT/'tmp/final_manuscript_build';work.mkdir(parents=True,exist_ok=True)
    current=work/'base.docx';d.save(current)
    for i,(marker,text,title,url) in enumerate(notes,1):
        dest=work/f'notes_{i}.docx'
        insert_note(str(current),str(dest),'footnote',marker,text,link_text=title,link_url=url);current=dest
    path=OUT/'VoiceCheck_Research_Manuscript.docx';path.write_bytes(current.read_bytes());print(path)

def course_report():
    source=ROOT/'output/lecturer_report/VoiceCheck_Project_Report_Mesbahuddin_Noori.docx'
    d=Document(source)
    replacements={
        'The current experiments use the English part of XMAD-Bench.':'The completed experiments use the English part of XMAD-Bench and a separately downloaded, pinned In-the-Wild evaluation subset. Wav2Vec2 is the primary temporal-window model and CNN is a secondary comparison. Training, the original tests, the full development study, the local web prototype and the external evaluation are complete. The additional external results and final interpretation appear in section 9.',
        'The experiments cover English recordings, known dataset conditions':'The experiments cover English recordings and one training seed. They include an external In-the-Wild subset, but do not establish performance for Dari or Pashto, all unseen generators, telephone audio or every recording device. Window overlap creates correlation, and short clips may provide only one distinct input.',
        'The cross-domain speaker sample is small.':'The original XMAD cross-domain speaker sample is small. The completed external cohort adds a different audio source, but anonymous XMAD speaker identifiers cannot be mapped reliably to the public-figure names in that cohort. Exact input overlap has been audited. These limits remain part of the interpretation.',
        'I will first keep the primary comparison':'I fixed the comparison and review rules before external prediction, audited the downloaded data and completed the independent-source evaluation without retraining. The final bundle contains the code, saved models, prediction evidence and presentation materials. Additional languages, more training seeds and a larger external cohort are future extensions beyond this completed project.',
        'The introduction, related work and implementation sections can be developed':'The separate research manuscript now includes the introduction, related work, methods, external results, discussion and conclusion. The scientific claim follows the results rather than assuming that the proposed stability rule must improve performance. Journal acceptance and a claim of universal novelty remain matters for independent review.',
    }
    for p in d.paragraphs:
        if p.text=='Deep Learning Project Progress Report':
            p.runs[0].text='Deep Learning Project Final Report'
        if p.text=='8. Ethics, Limitations and Remaining Work':p.text='8. Ethics, Limitations and Completion'
        if p.text=='Next steps':p.text='Completion and future extensions'
        if p.text.startswith('From the project folder in PowerShell,'):
            p.text='For first-time setup in the application folder, use Python 3.12 and run py -3.12 setup_demo.py. After setup, start the local server with:'
        if p.text=='.\\.venv-gpu\\Scripts\\python.exe manage.py runserver 127.0.0.1:8000':
            p.text='.\\.venv-release\\Scripts\\python.exe run_demo.py'
        for prefix,text in replacements.items():
            if p.text.startswith(prefix):p.text=text;break
        if 'earlier pure-inference results' in p.text:p.text=p.text.replace('earlier pure-inference results','earlier recorded baseline run under different measurement conditions')
        if 'original warm batch-one GPU inference means' in p.text:p.text=p.text.replace('original warm batch-one GPU inference means','original warm batch-one GPU decoding-plus-inference means')
        if 'These inference timings' in p.text:p.text=p.text.replace('These inference timings','These decoding, preprocessing and inference timings')
    d.add_page_break();heading(d,'9. Completed External Evaluation')
    para(d,f'I evaluated the full published 1,000-clip Modulate In-the-Wild subset after recording the model hashes and rules. The audit retained {N} recordings from {W["speakers"]} speakers and recorded {len(audit["excluded"])} exclusions. No result-based filtering or threshold changes were applied. The subset is balanced upstream and is not the entire original In-the-Wild dataset.')
    result_table(d,external)
    para(d,f'Wav2Vec2 corrected {W["corrected_errors"]} previous centre-window errors and introduced {W["introduced_errors"]} new ones. The change in balanced error was {W["mean_minus_center_balanced_error"]*100:+.3f} percentage points, with a speaker-cluster 95% interval of [{CI[0]*100:+.3f}, {CI[1]*100:+.3f}]. These results determine what can be claimed about averaging on this cohort.')
    review_table(d)
    para(d,'The cohort-ranked controls select the same accepted count without labels, while the development-fixed controls retain their original threshold and can therefore change external coverage. A referred recording is not counted as correctly classified. The full result files retain confusion matrices, class-specific referral rates, duration groups and measured GPU loading-plus-inference latency.')
    para(d,'The final submission includes a compatible CPU setup path, source code and checkpoints, an updated manuscript, an offline slide deck, speaking notes and deterministic demonstration samples. The standalone runtime verification is recorded in the evidence folder. The supported deployment is the tested local Django application; Docker remains optional and is not claimed as tested where Docker is unavailable.')
    d.core_properties.author='Mesbahuddin Noori'
    d.core_properties.subject='Deep Learning Project Final Report'
    path=OUT/'VoiceCheck_Final_Course_Report.docx';d.save(path);print(path)

def speaking_guide():
    d=document();para(d,'VoiceCheck: Presentation and Viva Guide','Title')
    para(d,'Mesbahuddin Noori, T01000692\nLecturer: Abdulmalik Mohammed\nTarget duration: 10-12 minutes, followed by questions')
    heading(d,'Presentation sequence')
    table(d,['Time','Explain or demonstrate'],[
        ['0:00-0:45','Introduce the security problem and the research question.'],
        ['0:45-2:00','Explain the data splits and the external test subset.'],
        ['2:00-3:15','Describe CNN and frozen Wav2Vec2; distinguish head training from full fine-tuning.'],
        ['3:15-4:15','Explain distinct temporal windows and the fixed review rules.'],
        ['4:15-6:45','Show the original, development and external results. Explain errors and coverage together.'],
        ['6:45-8:45','Run the local website and show the preselected Real, Fake and review examples.'],
        ['8:45-10:30','Discuss timing, false alarms, limitations and the supported conclusion.'],
        ['10:30-11:00','Close and invite questions.'],
    ],[1.1,5.4])
    heading(d,'Opening in simple English')
    para(d,'My project checks whether a speech recording is real or AI-generated. I first compared a CNN with a pretrained Wav2Vec2 model. I then studied whether looking at the start, middle and end of the same recording helps. I also tested whether agreement between those parts is a good reason to give an automatic answer. The key point is that we must report the mistakes and the number of recordings the system cannot answer automatically.')
    heading(d,'How to describe the final result')
    para(d,f'On the external subset of {N} recordings, Wav2Vec2 centre accuracy is {pct(W["center"]["accepted_accuracy"])} and the mean-window accuracy is {pct(W["mean"]["accepted_accuracy"])}. The stability rule gives automatic answers for {S["accepted"]} recordings and makes {S["errors"]} mistakes among them. At the same count, the centre-margin rule makes {MC["errors"]} mistakes and the mean-margin rule makes {MM["errors"]}. I therefore explain the observed trade-off rather than assume that agreement means a correct answer.')
    heading(d,'Live demonstration')
    for text in [
        'Before the presentation, complete first-time setup with Python 3.12. Keep the submitted folder and its models together.',
        'Double-click Start_Demo.cmd on Windows, or run the release environment\'s Python with run_demo.py. Open http://127.0.0.1:8000/.',
        'Choose Wav2Vec2 and Start, center and end. Upload the first supplied Real sample and explain the raw label and each window score.',
        'Upload the supplied Fake sample. If the model is wrong, state the dataset label and explain the mistake; do not change samples to hide it.',
        'Upload the supplied review example and explain why Human review needed is a referral, not a corrected answer.',
        'Show Compare both models if time permits. Explain that the two outputs are separate, not an ensemble average.',
        'If the server cannot start during the talk, use the saved verification and result evidence as a backup and identify it as a recorded demonstration.',
    ]:para(d,text,'List Number')
    heading(d,'Likely questions and suggested answers')
    pairs=[
        ('Why Wav2Vec2?','It provides pretrained speech features, which can reduce the amount of representation learning needed for a small downstream classifier. My backbone is frozen; the original paper\'s speech-recognition results do not guarantee deepfake detection.'),
        ('What was actually trained?','The CNN learns its feature extractor and classifier from the project training data. For Wav2Vec2, only the classification head is trained; the pretrained backbone stays frozen.'),
        ('What is the research contribution?','A controlled measurement of how temporal averaging and stability-based review behave compared with simple score controls, including an external source and computational cost. I do not claim to invent averaging or pretrained detection.'),
        ('Why can both models call a human recording Fake?','Both can learn patterns associated with the training sources and fail when recording conditions or sources change. A high uncalibrated score can still be incorrect.'),
        ('Why not use the test set to improve the threshold?','Changing a threshold after observing test results would use test information for development. I recorded the external rules before scoring and left them fixed.'),
        ('What does 99% accepted accuracy mean?','It only describes recordings receiving an automatic answer. The rejected or referred recordings must also be reported; they are not assumed to be correct.'),
        ('Why do short recordings need review?','The same repeated four-second waveform may appear at every position. That is one observation, not three independent votes.'),
        ('Can it detect Dari or Pashto?','The current study evaluates English only. The code can decode a recording, but that does not establish detection accuracy for another language.'),
        ('What is independent about the external evaluation?','It uses a separately sourced published subset that these project checkpoints did not train on, with exact model-input checks and rules fixed before prediction. Verified speaker identity disjointness and pretraining contamination remain uncertain.'),
        ('Is the displayed percentage confidence that the answer is correct?','No. It is an uncalibrated Fake model score. The 40%-60% band is a display review rule, not a measured confidence interval.'),
        ('Does the website require the full dataset?','No. It needs the application dependencies and saved model files. The dataset is required to reproduce training or dataset evaluation, not for a single upload.'),
        ('Can I say the paper is accepted or the method is universally new?','No. The manuscript reports completed experiments. Acceptance, novelty judgement and venue-specific requirements belong to journal review and author submission.'),
    ]
    for question,answer in pairs:heading(d,question,2);para(d,answer)
    heading(d,'Short explanation in Dari')
    p=para(d,'در این پروژه دو مدل را آموزش داده‌ام و بعد بررسی کرده‌ام که آیا تحلیل شروع، وسط و پایان صدا نتیجه را بهتر می‌کند یا خیر. نتیجهٔ درست فقط درصد دقت نیست؛ باید تعداد خطاها، تعداد فایل‌های ارجاع‌شده به انسان و زمان پردازش را هم نشان بدهم. توافق چند بخش، به تنهایی ثابت نمی‌کند که صدا واقعی یا جعلی است.')
    p.alignment=WD_ALIGN_PARAGRAPH.RIGHT;bi=OxmlElement('w:bidi');p._p.get_or_add_pPr().append(bi)
    for r in p.runs:r.font.name='Arial';r._r.get_or_add_rPr().get_or_add_rFonts().set(qn('w:cs'),'Arial')
    path=OUT/'VoiceCheck_Presentation_and_Viva_Guide.docx';d.save(path);print(path)

if __name__=='__main__':
    manuscript();course_report();speaking_guide()
    (OUT/'result_facts.json').write_text(json.dumps(dict(external=external,development=development,
        website=web,audit=audit,author_declarations=declarations),indent=2,allow_nan=False),encoding='utf-8')
