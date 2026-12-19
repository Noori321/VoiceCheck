"""Author the focused literature review with editable Word structure and footnotes."""
from pathlib import Path
import sys,json,csv,shutil,zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tmp/doc_deps'))
SKILL=Path('C:/Users/Admin2/.codex/plugins/cache/openai-primary-runtime/documents/26.1205.12249/skills/documents')
sys.path.insert(0,str(SKILL/'scripts'))
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from insert_note import insert_note

OUT=ROOT/'output/literature_review'
papers=json.loads((OUT/'papers_catalog.json').read_text(encoding='utf-8'))
byid={p['id']:p for p in papers}
byid['P03']['doi']='10.1109/ICASSP39728.2021.9414234'
byid['P06']['doi']='10.1109/ICASSP43922.2022.9747766'
byid['P10']['doi']='10.21437/Interspeech.2022-108'

# Each entry separates published evidence from reviewer interpretation.
R={
'P01':dict(role='Foundational benchmark',method='The challenge defines logical-access synthetic/converted speech and physical-access replay tasks, with fixed protocols and baseline countermeasures.',finding='The paper establishes common evaluation using EER and tandem detection cost. Results depend on the attack scenario rather than one universal notion of fake speech.',limit='Its controlled challenge conditions do not establish reliability on arbitrary consumer recordings. Replay and AI synthesis are different threat models.',use='Use it to define spoofing, explain earlier ASVspoof work and justify strict held-out evaluation. Your main final dataset remains English XMAD, not ASVspoof.',loc='Sections 2-4',tag='Controlled LA/PA benchmark; EER and t-DCF'),
'P02':dict(role='Pretrained-model foundation',method='A convolutional feature encoder and Transformer learn speech representations through masked self-supervision, followed by supervised speech-recognition adaptation.',finding='Strong speech-recognition results show the value of unlabeled pretraining. The paper evaluates word error rate, not binary deepfake-detection accuracy.',limit='Speech-recognition success alone does not demonstrate spoofing discrimination or reliable probabilities for real/fake classification.',use='Cite it for the origin of Wav2Vec2. Explain that your frozen backbone and binary head are a downstream adaptation, not reproduction of its speech-recognition experiments.',loc='Sections 2, 4-6',tag='Self-supervised speech representations; ASR WER'),
'P03':dict(role='Raw-waveform detector',method='RawNet2 is adapted to consume waveforms directly and learn an anti-spoofing classifier, with experiments on ASVspoof 2019 logical access.',finding='The reported systems address difficult attacks such as A17, and fusion with baseline countermeasures improves the complete LA evaluation.',limit='Attack-specific benchmark success and score fusion do not prove transfer to a different source corpus. Raw waveform processing differs from your mel-spectrogram CNN.',use='Explain the distinction between handcrafted or transformed spectral inputs and learned waveform front ends. Treat RawNet2 as related work, not as your implemented baseline.',loc='Sections 3-5',tag='Raw waveform learning; ASVspoof 2019 LA'),
'P04':dict(role='Dataset and spectral-artifact study',method='WaveFake supplies generated audio from several architectures across two languages, studies signal statistics and provides baseline detectors.',finding='Its analysis finds generation-related spectral differences and performance trade-offs between neural and conventional classifiers.',limit='A finite generator collection and proxy data cannot establish coverage of every modern synthesis system. Benchmark-specific artifacts can be fragile.',use='Support the need for generator diversity and carefully describe what your log-mel CNN can learn. Do not call WaveFake an additional dataset used in your completed run.',loc='Sections 3-6',tag='Multiple generators; spectral analysis and baselines'),
'P05':dict(role='Multimodal dataset context',method='FakeAVCeleb constructs real and manipulated audio/video combinations and evaluates unimodal, ensemble and multimodal approaches.',finding='Audio manipulation and visual manipulation can vary independently. A forged-video label should not automatically become a forged-audio label.',limit='Celebrity video, lip synchronization and visual evidence differ from standalone uploaded WAV recordings. Diversity in a dataset is not proof of fairness in your model.',use='Use this paper to define the boundary of your audio-only scope and the importance of correct audio labels. Multimodal detection remains outside the implemented project.',loc='Sections 3-6 and benchmark appendix',tag='Audio-video combinations; contextual rather than direct baseline'),
'P06':dict(role='Specialized anti-spoofing architecture',method='AASIST uses heterogeneous graph attention to combine spectral and temporal evidence, with a max graph operation and an altered readout.',finding='On its reported ASVspoof protocol, AASIST improves min t-DCF relative to its baseline; a lightweight AASIST-L variant has about 85,000 parameters.',limit='The reported gain belongs to its own training/evaluation protocol. It does not establish that any small CNN or any frozen pretrained classifier will match it.',use='Show that architecture research already models both time and frequency. Your novelty claim should concern an applied controlled comparison, not inventing temporal/spectral detection.',loc='Sections 3-5',tag='Graph attention; ASVspoof 2019 LA'),
'P07':dict(role='Data augmentation method',method='RawBoost combines convolutive distortion, signal-dependent impulsive noise and stationary additive noise to simulate nuisance variation directly on waveforms.',finding='The ASVspoof 2021 LA experiments report improved detection without collecting extra noise or room-response recordings.',limit='The evidence is protocol-specific and oriented toward telephony-style nuisance variation. Augmentation alone does not guarantee robustness to every unseen generator.',use='Motivate a future train-only augmentation ablation. RawBoost has not been applied in your completed experiment, so it belongs in related work and proposed extensions.',loc='Sections 3-5',tag='Waveform augmentation; ASVspoof 2021 LA'),
'P08':dict(role='Direct Wav2Vec2 anti-spoofing precedent',method='The authors adapt a self-supervised Wav2Vec2 front end with fine-tuning, aggregation and data augmentation for spoofing/deepfake detection.',finding='ASVspoof 2021 LA and DF experiments report large relative EER reductions against their stated baseline. The front end benefits from external pretraining data.',limit='Fine-tuning and augmentation differ from your frozen feature extractor. Its percentages cannot be compared directly with your XMAD accuracy.',use='This is a central citation proving that Wav2Vec2 for anti-spoofing is established. Position your work as a smaller frozen-feature comparison with explicit domain-shift analysis.',loc='Sections 4-8',tag='Fine-tuned SSL plus augmentation; LA/DF EER'),
'P09':dict(role='Direct frozen-feature/downstream-classifier precedent',method='The system extracts contextualized representations from Wav2Vec2 layers and trains an adapted downstream classifier with scenario-specific augmentation and adaptation data.',finding='The authors evaluate ASVspoof 2021 and ADD 2022, including noisy, codec and partial-fake conditions, and report competitive challenge outcomes.',limit='Its layer aggregation, augmentation and adaptation settings differ from your last-layer mean/std features. It does not validate your exact center-window and head design.',use='Another essential citation: pretrained features with a downstream deepfake classifier are not a new invention. State exactly how your simpler fixed representation and evaluation differ.',loc='Sections 2-5',tag='Wav2Vec2 representations; ASVspoof 2021 and ADD 2022'),
'P10':dict(role='Direct generalization and fair-comparison precedent',method='Twelve detector architectures are reimplemented under more uniform settings and tested on a newly collected 37.9-hour In-the-Wild corpus.',finding='Performance deteriorates strongly on realistic external audio. Feature choice and recording length affect results independently of architecture.',limit='The external corpus and historical generators differ from English XMAD. The study identifies generalization problems rather than guaranteeing a universal remedy.',use='Use this as direct support for matched preprocessing, separate cross-domain reporting and caution about four-second cropping. Do not claim to be first to compare architectures fairly.',loc='Sections 3-6',tag='Uniform re-evaluation; external In-the-Wild test'),
'P11':dict(role='Challenge-wide generalization analysis',method='The ASVspoof 2021 analysis examines logical access, physical access and deepfake tasks, hidden subsets and post-challenge findings across participating systems.',finding='Transmission/compression resilience does not remove source-dataset mismatch. The DF results reveal persistent generalization difficulties between data sources.',limit='A challenge-wide analysis combines methods and conditions, rather than a controlled experiment with your exact two classifiers.',use='Separate channel robustness from source/generator robustness in your discussion. Report test-domain identity and do not interpret one held-out accuracy as deployment assurance.',loc='Sections II-VII',tag='LA/PA/DF analyses; source and channel mismatch'),
'P12':dict(role='Modern benchmark design',method='The 2024 ASVspoof 5 overview introduces crowdsourced recordings, diverse speakers, surrogate-driven attacks, adversarial conditions and revised evaluation tracks.',finding='The benchmark broadens the threat model and presents baseline and submission behavior under more challenging conditions.',limit='This is an overview of ASVspoof 5, not an evaluation of your English XMAD implementation. More realistic data still require explicit protocol interpretation.',use='Explain why older, cleaner benchmark results can be insufficient. Use it for future validation ideas without claiming you trained on ASVspoof 5.',loc='Sections 2-7',tag='Crowdsourced speech and adversarial attacks; benchmark overview'),
'P13':dict(role='Primary dataset and closest evaluation precedent',method='XMAD-Bench constructs training, in-domain and cross-domain evaluation partitions across seven languages, with different sources and generation methods in the challenging test.',finding='Across evaluated detectors, cross-domain performance falls sharply despite near-perfect in-domain results. This motivates explicit transfer evaluation.',limit='The full paper studies a multilingual benchmark; your experiment uses English only. Its published scores are not your results and need not use your architecture or split derivation.',use='Cite it for dataset provenance and the established generalization problem. Your train/dev speaker split and compact CNN versus frozen-head experiment are your local protocol choices.',loc='Sections 3-5 and 7-9',tag='In-domain versus cross-domain benchmark; seven languages'),
'P14':dict(role='Recent challenge results and calibration',method='The 2026 ASVspoof 5 results paper analyzes challenge systems, adversarial and compression effects, cross-dataset transfer and calibration.',finding='Even strong challenge systems remain vulnerable under distribution shifts. The paper explicitly examines calibration in addition to detection performance.',limit='Performance depends on training conditions and evaluated systems. It cannot certify a softmax score from your model as a probability of correctness.',use='Support your uncalibrated-score warning and separate discrimination, calibration and deployment reliability. Calibration analysis is future work in your project, not a completed result.',loc='Sections III-VI, especially discussion of cross-dataset evaluation and calibration',tag='Challenge results, cross-dataset testing and calibration'),
'P15':dict(role='Recent efficient-adaptation precedent',method='Meta-learned LoRA inserts trainable low-rank adapters into a largely frozen SSL backbone and uses attack types as domains for meta-learning.',finding='The inspected author manuscript reports average EER of 5.30% versus 8.84% for its full-fine-tuning comparison across six corpora, with about 1.1% of the updated backbone parameter count.',limit='A frozen backbone with trainable adapters differs from a completely frozen extractor and head-only training. Its corpus average cannot be ranked against your XMAD accuracy.',use='Efficient transfer and cross-domain learning are already active research. Treat this as a possible extension; do not claim that low-compute pretrained detection is an unexplored field.',loc='Abstract and experimental results/discussion',tag='Parameter-efficient LoRA and meta-learning; six-corpus EER'),
}

doc=Document();sec=doc.sections[0]
sec.page_width=Inches(8.5);sec.page_height=Inches(11)
sec.top_margin=sec.bottom_margin=sec.left_margin=sec.right_margin=Inches(1)
for name in ['Normal','Title','Heading 1','Heading 2','Heading 3','Caption','Header','Footer']:
    st=doc.styles[name];st.font.name='Times New Roman'
    st._element.get_or_add_rPr().rFonts.set(qn('w:ascii'),'Times New Roman')
    st._element.get_or_add_rPr().rFonts.set(qn('w:hAnsi'),'Times New Roman')
    st.font.color.rgb=RGBColor(0,0,0)
    for node in st.element.xpath('./w:rPr/w:rFonts'):
        for a in ['asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme']:node.attrib.pop(qn('w:'+a),None)
doc.styles['Normal'].font.size=Pt(12)
doc.styles['Normal'].paragraph_format.line_spacing=1.1
doc.styles['Normal'].paragraph_format.space_after=Pt(6)
for name,size in [('Title',19),('Heading 1',15),('Heading 2',13),('Heading 3',12)]:
    doc.styles[name].font.size=Pt(size);doc.styles[name].font.bold=True
    doc.styles[name].paragraph_format.space_before=Pt(12)
    doc.styles[name].paragraph_format.space_after=Pt(6)
    doc.styles[name].paragraph_format.keep_with_next=True
for b in doc.styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):b.set(qn('w:val'),'nil')
for name in ['Footnote Text','Footnote Reference']:
    if name not in doc.styles:
        from docx.enum.style import WD_STYLE_TYPE
        doc.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH if name.endswith('Text') else WD_STYLE_TYPE.CHARACTER)
    doc.styles[name].font.name='Times New Roman'
    doc.styles[name].font.size=Pt(9)
doc.styles['Footnote Text'].paragraph_format.line_spacing=1
doc.styles['Footnote Text'].paragraph_format.space_after=Pt(2)

f=sec.footer.paragraphs[0];f.alignment=WD_ALIGN_PARAGRAPH.CENTER
run=f.add_run('Mesbahuddin Noori, T01000692   ');run.font.size=Pt(9)
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');f._p.append(field)

notes=[]
seen_citations=set()
def para(text='',style=None):return doc.add_paragraph(text,style)
def heading(text,level=1):return doc.add_heading(text,level)
def page(title):doc.add_page_break();heading(title)
def cite(p,pid,locator=None):
    paper=byid[pid];marker=f'[[FN{len(notes)+1:03d}]]';p.add_run(marker)
    first=paper['authors'].split(',')[0]
    authors=paper['authors'] if len(paper['authors'])<100 else first+' et al.'
    if pid in seen_citations:
        text=f'{first} et al., "{paper["title"]}," {locator or R[pid]["loc"]}.'
    else:
        venue=paper['venue'].split(';')[0]
        text=f'{authors}, "{paper["title"]}," {venue} ({paper["year"]}), {locator or R[pid]["loc"]}.'
    seen_citations.add(pid)
    notes.append((marker,text,paper['title'],paper['url']))
def link(p,url,label=None):
    rid=p.part.relate_to(url,RT.HYPERLINK,is_external=True)
    h=OxmlElement('w:hyperlink');h.set(qn('r:id'),rid)
    r=OxmlElement('w:r');pr=OxmlElement('w:rPr')
    font=OxmlElement('w:rFonts');font.set(qn('w:ascii'),'Times New Roman');font.set(qn('w:hAnsi'),'Times New Roman');pr.append(font)
    color=OxmlElement('w:color');color.set(qn('w:val'),'174A7E');pr.append(color)
    sz=OxmlElement('w:sz');sz.set(qn('w:val'),'20');pr.append(sz)
    r.append(pr);t=OxmlElement('w:t');t.text=label or url;r.append(t);h.append(r);p._p.append(h)
def table(headers,rows,widths):
    t=doc.add_table(rows=1,cols=len(headers));t.autofit=False
    for col,w in zip(t.columns,widths):col.width=Inches(w)
    for c,h,w in zip(t.rows[0].cells,headers,widths):
        c.width=Inches(w);c.text=h
        sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'E8ECEF');c._tc.get_or_add_tcPr().append(sh)
        for run in c.paragraphs[0].runs:run.bold=True
    repeat=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(repeat)
    for row in rows:
        cells=t.add_row().cells
        for c,value,w in zip(cells,row,widths):c.width=Inches(w);c.text=str(value)
    for row in t.rows:
        nosplit=OxmlElement('w:cantSplit');row._tr.get_or_add_trPr().append(nosplit)
        for c in row.cells:
            for p in c.paragraphs:
                p.paragraph_format.space_after=Pt(4);p.paragraph_format.space_before=Pt(3)
                for r in p.runs:r.font.name='Times New Roman';r.font.size=Pt(10)
            borders=OxmlElement('w:tcBorders')
            for side in ['top','left','bottom','right']:
                b=OxmlElement('w:'+side);b.set(qn('w:val'),'single');b.set(qn('w:sz'),'4');b.set(qn('w:color'),'D9D9D9');borders.append(b)
            c._tc.get_or_add_tcPr().append(borders)
    return t

# Supplied assignment cover gives the institution and department.
for text,size in [('Afghan International Islamic University',18),('Department of Artificial Intelligence',15)]:
    p=para(text);p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    for r in p.runs:r.font.size=Pt(size)
para()
p=para('Literature Review and Research Gap','Title');p.alignment=WD_ALIGN_PARAGRAPH.CENTER
p=para('AI-Generated Voice Detection Using Deep Learning');p.alignment=WD_ALIGN_PARAGRAPH.CENTER
p=para('A focused review of 15 research papers, 2019-2026');p.alignment=WD_ALIGN_PARAGRAPH.CENTER
para()
for text in ['Student: Mesbahuddin Noori','Student ID: T01000692','Lecturer: Abdulmalik Mohammed','Course: Deep Learning','Prepared: 7 December 2026']:
    p=para(text);p.alignment=WD_ALIGN_PARAGRAPH.CENTER
para()
para('Step 1 only: understand related work, identify a defensible gap and define the project contribution. This document does not claim a new model architecture or a publication-ready novelty finding.')

page('1. Scope and review method')
para('The project compares a compact spectrogram CNN trained from scratch with a frozen pretrained Wav2Vec2 feature extractor and a trainable binary classifier. The final experiment uses English XMAD-Bench and a local Django upload interface. This review selects directly relevant method and benchmark papers, then connects them to that implemented scope.')
heading('Sources and selection',2)
para('The search used arXiv, official ISCA Archive proceedings, ACL Anthology, NeurIPS proceedings and IEEE publication records. arXiv appears in the resource poster you shared. Official publisher and conference records supply bibliographic verification; open author manuscripts supply lawful full-text access. Discovery tools and article-sharing sites are not treated as stronger evidence than the original paper.')
para('The focused search was performed on 7 December 2026. Search concepts included audio deepfake generalization, Wav2Vec2 anti-spoofing, augmentation, RawNet2, AASIST, modern benchmarks and parameter-efficient adaptation. Inclusion required relevance to audio classification, speech representations, evaluation under distribution shift, or a clearly identified scope boundary. General face-only deepfake papers and unverifiable citations were excluded.')
para('This is a targeted narrative review, not an exhaustive systematic review or meta-analysis. Fifteen distinct works are included. P12 and P14 concern the same challenge but are different papers: a 2024 overview and a 2026 evaluation analysis. Revised arXiv versions of the same paper are not counted as separate studies. Publication years and preprint dates are distinguished in each entry.')
heading('How evidence is reported',2)
para('Each paper entry records the research approach, reported finding, a reviewer assessment of transfer limitations, relevance to this project, source sections and complete clickable links. Paper IDs P01-P15 connect the matrix and synthesis to those entries. Native Word footnotes identify sources for scholarly claims. Downloaded files are author/publisher originals, not text copied into this review.')
para('EER is an error rate where lower is better; accuracy is a proportion correct where higher is better. Word error rate measures transcription, not spoof detection. min t-DCF measures a different verification-related operating objective. Published results under different corpora, conditions and metrics are not placed into a misleading universal leaderboard.')

page('2. Thematic literature review')
heading('2.1 Benchmarks define what success means',2)
p=para('ASVspoof 2019 provides a shared framework for distinguishing synthetic, converted and replayed speech, with scenario-specific protocols and cost measures. This is a foundation for reproducible evaluation rather than evidence that a detector will work on any uploaded recording.');cite(p,'P01')
p=para('WaveFake adds generator-diverse audio and spectral analysis. Its baseline trade-offs reinforce the need to test across generation conditions rather than assume that a neural classifier is always more robust.');cite(p,'P04')
p=para('FakeAVCeleb broadens evaluation to audio-video combinations. For an audio-only project its key lesson is label discipline: a manipulated visual track does not determine whether the audio itself is synthetic.');cite(p,'P05')
heading('2.2 Representation learning has several established routes',2)
p=para('Wav2Vec2 establishes self-supervised speech representation learning, but its original task is speech recognition. A downstream detector needs its own evidence of real/fake discrimination.');cite(p,'P02')
p=para('RawNet2 learns from waveforms directly. AASIST models interactions between spectral and temporal information. These are distinct alternatives to the project\'s simple log-mel CNN and should be described as related methods, not implemented components.');cite(p,'P03');cite(p,'P06')

page('2. Thematic review, continued')
heading('2.3 Pretraining and augmentation are established anti-spoofing tools',2)
p=para('Tak and colleagues adapt Wav2Vec2 using fine-tuning and augmentation. The Vicomtech system combines pretrained contextual features with a downstream classifier and scenario adaptation. Together, these papers rule out a novelty claim that merely using Wav2Vec2 for deepfake classification is new.');cite(p,'P08');cite(p,'P09')
p=para('RawBoost provides a practical augmentation route for nuisance variability. Its relevance here is a proposed train-only ablation; the completed project has not measured an augmentation gain.');cite(p,'P07')
heading('2.4 Evaluation must test transfer, not just familiarity',2)
p=para('Müller and colleagues show that preprocessing choices influence apparent architectural performance and that models deteriorate on external realistic audio. Their work supports keeping preprocessing matched and treating four-second windows as a limitation to evaluate.');cite(p,'P10')
p=para('The ASVspoof 2021 analysis separates channel effects from dataset mismatch, while ASVspoof 5 expands speaker, acoustic and adversarial conditions. A new generator, a new recording source and a new codec are different shifts and should not be conflated.');cite(p,'P11');cite(p,'P12')
p=para('XMAD explicitly measures the in-domain/cross-domain gap across different sources and generators. The 2026 ASVspoof 5 analysis also investigates calibration and cross-dataset behavior. Therefore generalization and confidence reliability are established research problems, not discoveries unique to this project.');cite(p,'P13');cite(p,'P14')
p=para('Recent meta-learned LoRA work studies efficient adaptation of a mostly frozen speech backbone. This further narrows the defensible contribution: head-only feature extraction is a simple experimental choice, while parameter-efficient generalization already has dedicated methods.');cite(p,'P15')

page('3. Evidence comparison matrix')
para('The matrix compares purpose and relevance. Detailed source links, findings and limitations appear in Section 6. It does not rank numerical scores obtained under different protocols.')
for start,end in [(0,5),(5,10),(10,15)]:
    if start:page('3. Evidence comparison matrix, continued')
    rows=[]
    for paper in papers[start:end]:
        r=R[paper['id']]
        rows.append([paper['id']+'\n'+str(paper['year']),paper['short'],r['tag'],r['use']])
    table(['Paper','Study','Approach / evaluation focus','Use in this project'],rows,[.55,1.15,1.9,2.9])
    para('Interpretation: the last column is this review\'s assessment of relevance. It is not a claim that the paper implemented or evaluated VoiceCheck. Full evidence and citations appear in the corresponding paper entries.')

page('4. Research gap within the project scope')
heading('4.1 The established field-level gap',2)
p=para('The reviewed generalization studies and benchmark analyses show that strong in-domain detection can coexist with poor transfer to unfamiliar audio. Efficient adaptation and calibration are also active topics. The unresolved practical issue is dependable behavior under specified distribution shifts, including false alarms on genuine speech, rather than the absence of a pretrained model.');cite(p,'P10');cite(p,'P13');cite(p,'P14');cite(p,'P15')
heading('4.2 The question your implemented project can answer',2)
para('Within the selected English XMAD experiment, how does a frozen Wav2Vec2 representation with a small trainable head compare with a compact log-mel CNN when both receive the same audio windows, training/development partitions and held-out in-domain and cross-domain tests? The comparison should expose both false alarms and computational cost.')
heading('4.3 Recommended research-gap statement',2)
para('Although pretrained speech models and specialized anti-spoofing architectures are established, reliable detection across recording sources and generation methods remains difficult. For a resource-constrained English audio prototype, a transparent evaluation is needed to determine the trade-off between a compact spectrogram CNN and frozen Wav2Vec2 features under the same preprocessing and speaker-separated protocol. This project addresses that applied evaluation question by reporting in-domain and cross-domain discrimination, class-specific mistakes and inference latency, and by connecting those results to a runnable upload interface.')
para('This is a synthesis and project positioning derived from the reviewed papers and local experimental scope. It is an applied comparative study of a known gap. The focused search does not establish that no previous publication has made a similar comparison, and it does not justify a first-ever or state-of-the-art claim.')
heading('4.4 A suitable title',2)
para('Comparing a Spectrogram CNN and Frozen Wav2Vec2 Features for English Audio Deepfake Detection Under Domain Shift')

page('5. Research questions and contribution boundaries')
table(['Question','Evidence available / interpretation'],[
 ['RQ1. Which approach performs better in-domain?','Use the same 21,368-file test. Report accuracy, precision, recall, F1, macro F1 and AUC.'],
 ['RQ2. How much does performance change cross-domain?','Use the separate 39,690-file test. Report each model\'s drop and both error classes.'],
 ['RQ3. What is the latency trade-off?','Compare batch-one warm CUDA timings on the same machine; keep CPU website timing separate.'],
 ['RQ4. Does the UI communicate the limitations?','Demonstrate same-upload comparison and score warnings. No formal usability study has been performed.']
 ],[2.3,4.2])
heading('What your completed results support',2)
para('The saved run 20261205_101420_772501 reports in-domain accuracy of 99.94% for CNN and 96.93% for Wav2Vec2; cross-domain accuracy is 52.89% and 68.66%. Supplemental AUC is 0.4423 and 0.7598 cross-domain. These are your local results, not quoted published scores. Wav2Vec2 improves cross-domain accuracy in this experiment while CNN is faster and more accurate in-domain.')
para('External pretraining gives Wav2Vec2 prior speech exposure that the CNN does not receive. This is a comparison of complete approaches, not a causal test of architecture under equal total training exposure.')
para('The source/generator shift also produces many false alarms on human recordings. A high softmax score is not an established confidence level. The contributions are an auditable English-only comparison, explicit transfer/error analysis and a local demonstration. The 40-60% display band is a heuristic, not calibrated uncertainty.')
heading('What remains future work',2)
para('Multiple seeds, speaker-cluster uncertainty estimates, train-only augmentation ablations, adapter or full fine-tuning, calibrated scores, longer or multiple audio windows, subgroup fairness checks and new untouched external tests have not been completed. Literature motivates these extensions but cannot supply experimental evidence on behalf of this project.')
para('The cross-domain test has only three speaker IDs. No claim follows about Persian/Dari performance, all seven XMAD languages, real-world forensic reliability or independent deployment safety. Once test results guide new development, disclose that and reserve fresh data for the next final assessment.')

for paper in papers:
    pid=paper['id'];r=R[pid]
    page(f'6. {pid}: {paper["title"]}')
    p=para(f'{paper["authors"]}. {paper["venue"]}. Review year: {paper["year"]}.')
    p.paragraph_format.space_after=Pt(8)
    heading('Research approach and reported finding',2)
    p=para(r['method']+' '+r['finding']);cite(p,pid)
    heading('Limitations for transfer to this project',2)
    para('Reviewer assessment: '+r['limit'])
    heading('Connection to your research gap',2)
    para(r['use'])
    para('Reading focus: '+r['loc']+'. Evidence type: '+r['role']+'.')
    heading('Complete links and local copy',2)
    p=para('Publication / official record: ');link(p,paper['url'])
    p=para('Open PDF: ');link(p,paper['pdf'])
    if paper['doi']:
        p=para('Persistent DOI: ');link(p,'https://doi.org/'+paper['doi'])
    if paper.get('status')=='downloaded':
        para(f'Local copy: {paper["file"]} ({paper["pages"]} PDF pages). The version downloaded may be an author manuscript rather than the publisher layout.')
    else:para('Local copy unavailable. Use the complete source and PDF links above; download status is recorded in the catalog.')

page('7. Integrated literature-review draft')
para('The following connected text can be adapted for your report after you read the main papers. Paper IDs are stable cross-references, not a substitute for citations in the final document.')
p=para('Audio spoofing research initially benefits from shared benchmarks that define threat models, labels and operating costs. ASVspoof 2019 distinguishes logical-access and physical-access conditions, while WaveFake adds generator-focused audio analysis and baselines. These resources show why evaluation design and dataset construction are part of the research method rather than incidental implementation details.');cite(p,'P01');cite(p,'P04')
p=para('Detector design spans learned waveform processing and explicit spectral/temporal modeling. RawNet2 and AASIST provide representative examples. In parallel, Wav2Vec2 enables reusable speech representations, which subsequent anti-spoofing work adapts through fine-tuning or downstream classification. The existence of these approaches means that adopting a pretrained model is a methodological choice, not by itself a novel contribution.');cite(p,'P03');cite(p,'P06');cite(p,'P02');cite(p,'P08');cite(p,'P09')
p=para('The more persistent difficulty is transfer. Uniform re-evaluation on external audio, challenge analyses and XMAD all caution against treating familiar-domain performance as evidence of reliable generalization. Modern benchmarks also investigate adversarial attacks, compression and calibration. Recent meta-learned LoRA results show that efficient adaptation already receives explicit attention. Against this background, the present project contributes a constrained empirical comparison and practical demonstration, with transparent reporting of errors and runtime.');cite(p,'P10');cite(p,'P11');cite(p,'P13');cite(p,'P14');cite(p,'P15')
para('The completed English results should therefore be interpreted as evidence about two particular approaches under one protocol. They support a discussion of the accuracy/latency/generalization trade-off, while leaving broader language coverage, calibration and robust deployment as future work. This interpretation preserves a clear separation between the established literature and the claims earned by the local experiment.')

page('8. Reading order and bibliography')
heading('Read these first',2)
para('Start with P13 (your dataset), P10 (fair comparison and generalization), P08 and P09 (direct pretrained anti-spoofing precedents), then P15 and P14 (recent efficient adaptation and reliability analysis). Next read P02 for the pretrained model foundation, P06/P03 for architecture context, and P07 for a possible extension. P01/P04/P12 explain benchmark history. P05 defines the audio-only boundary.')
heading('Bibliography and access notes',2)
para('The entries below identify all 15 distinct works. Every paper entry in Section 6 contains a complete source URL, PDF URL and DOI link where verified. For records with an arXiv DOI, that DOI identifies the open manuscript rather than a publisher version. The local file catalog records download status, byte size, page count and SHA-256.')
for paper in papers:
    p=para(f'{paper["id"]}. {paper["authors"]}. "{paper["title"]}." {paper["venue"]} ({paper["year"]}).')
    p.paragraph_format.keep_with_next=True
    p=para();link(p,paper['url'])
    p.paragraph_format.space_after=Pt(10)

heading('Evidence and version limits',2)
para('Source abstracts, the downloaded full texts, method descriptions, experimental discussions and conclusions informed this focused review. The literature is interpreted rather than copied. Version differences exist: for example, the WaveFake repository abstract and downloaded paper differ in reported dataset counts, so this review avoids relying on that disputed count. Preprint and publication dates are recorded separately where relevant.')
para('Local project evidence comes from artifacts/xmad_en/manifests/summary.json and the full run reports under artifacts/runs/20261205_101420_772501. No new model training or dataset download is part of this literature-review step. Downloaded items are research papers only.')

doc.core_properties.title='Literature Review and Research Gap: AI-Generated Voice Detection'
doc.core_properties.author='Mesbahuddin Noori'
doc.core_properties.subject='Focused literature review of 15 papers and applied research-gap positioning'
draft=ROOT/'tmp/literature_draft.docx';doc.save(draft)
for marker,text,title,url in notes:
    nextfile=ROOT/'tmp/literature_next.docx'
    insert_note(str(draft),str(nextfile),'footnote',marker,text,link_text=title,link_url=url)
    nextfile.replace(draft)
final=OUT/'VoiceCheck_Literature_Review_and_Research_Gap.docx'
shutil.copyfile(draft,final)
(OUT/'papers_catalog.json').write_text(json.dumps(papers,indent=2,ensure_ascii=False),encoding='utf-8')
with (OUT/'download_index.csv').open('w',newline='',encoding='utf-8-sig') as f:
    fields=['id','year','title','authors','venue','url','pdf','doi','status','file','pages','bytes','sha256']
    w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(papers)
(OUT/'READ_ME.txt').write_text('''STEP 1: LITERATURE REVIEW AND RESEARCH GAP
Open the Word file first. It contains the focused synthesis, comparison matrix,
research gap, questions, 15 paper reviews, full links and bibliography.
The papers/ folder contains original open-access PDF copies.
Paper IDs P01-P15 match the Word document and download_index.csv.
Keep this folder structure when sharing the document and PDFs together.
The document is a focused narrative review, not an exhaustive systematic review.
Your contribution is a controlled applied comparison of a known gap, not a
claim of inventing Wav2Vec2 anti-spoofing or solving generalization.
No model training or project source changes were made in this step.
''',encoding='utf-8')
print(final)
print('Papers:',len(papers),'Downloaded:',sum(p.get('status')=='downloaded' for p in papers),'Native footnotes:',len(notes))
