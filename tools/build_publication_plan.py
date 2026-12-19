"""Create a bilingual research proposal, keeping measured and proposed work separate."""
from pathlib import Path
import sys,json,csv,shutil
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tmp/doc_deps'))
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
SKILL=Path('C:/Users/Admin2/.codex/plugins/cache/openai-primary-runtime/documents/26.1208.11412/skills/documents')
sys.path.insert(0,str(SKILL/'scripts'))
from insert_note import insert_note

OUT=ROOT/'output/research_plan';OUT.mkdir(parents=True,exist_ok=True)
PILOT=ROOT/'artifacts/research/window_dev_pilot_20261209'
metrics=json.loads((PILOT/'metrics.json').read_text())
comparators=json.loads((PILOT/'post_pilot_comparators.json').read_text())
with (PILOT/'recordings.csv').open() as f:records=list(csv.DictReader(f))
refs=[
 ('Nicolas Müller et al.','Does Audio Deepfake Detection Generalize?','Interspeech 2022; sections 4-6','https://www.isca-archive.org/interspeech_2022/muller22_interspeech.html'),
 ('Octavian Pascu et al.','Towards generalisable and calibrated audio deepfake detection with self-supervised representations','Interspeech 2024, 4828-4832','https://www.isca-archive.org/interspeech_2024/pascu24_interspeech.html'),
 ('Xiang Li, Pin-Yu Chen, and Wenqi Wei','Measuring the Robustness of Audio Deepfake Detection under Real-World Corruption','arXiv:2503.17577, revised July 2026','https://arxiv.org/abs/2503.17577'),
 ('Nur Elabid and Mahmud Esad Arar','Do Layer Rankings Survive Silence Trimming? The Silence Shortcut in Frozen WavLM Representations for Audio Deepfake Detection','arXiv:2611.32457, November 2026; preprint','https://arxiv.org/abs/2611.32457'),
 ('Ioan-Paul Ciobanu et al.','XMAD-Bench: Cross-Domain Multilingual Audio Deepfake Benchmark','Findings of EACL 2026, 3109-3120','https://aclanthology.org/2026.findings-eacl.162/'),
 ('Yonatan Geifman and Ran El-Yaniv','SelectiveNet: A Deep Neural Network with an Integrated Reject Option','ICML 2019, PMLR 97, 2151-2159','https://proceedings.mlr.press/v97/geifman19a.html'),
]
doc=Document();sec=doc.sections[0]
sec.page_width=Inches(8.5);sec.page_height=Inches(11)
sec.top_margin=sec.bottom_margin=sec.left_margin=sec.right_margin=Inches(1)
for name in ['Normal','Title','Heading 1','Heading 2','Footer']:
 s=doc.styles[name];s.font.name='Times New Roman';s.font.color.rgb=RGBColor(0,0,0)
 s.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:cs'),'Times New Roman')
 for node in s.element.xpath('./w:rPr/w:rFonts'):
  for a in ['asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme']:node.attrib.pop(qn('w:'+a),None)
doc.styles['Normal'].font.size=Pt(12);doc.styles['Normal'].paragraph_format.line_spacing=1.1
doc.styles['Normal'].paragraph_format.space_after=Pt(6)
for name,size in [('Title',19),('Heading 1',15),('Heading 2',13)]:
 doc.styles[name].font.size=Pt(size);doc.styles[name].font.bold=True
 doc.styles[name].paragraph_format.keep_with_next=True
for b in doc.styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):b.set(qn('w:val'),'nil')
for name in ['Footnote Text','Footnote Reference']:
 if name not in doc.styles:
  from docx.enum.style import WD_STYLE_TYPE
  doc.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH if name.endswith('Text') else WD_STYLE_TYPE.CHARACTER)
 doc.styles[name].font.name='Times New Roman';doc.styles[name].font.size=Pt(9)
footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
footer.add_run('Mesbahuddin Noori / Research proposal / ')
fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');footer._p.append(fld)
notes=[]
def p(text):return doc.add_paragraph(text)
def fa(text,title=False):
 para=doc.add_paragraph(text,'Heading 1' if title else None)
 para.alignment=WD_ALIGN_PARAGRAPH.RIGHT
 bidi=OxmlElement('w:bidi');para._p.get_or_add_pPr().append(bidi)
 for r in para.runs:
  pr=r._r.get_or_add_rPr();rtl=OxmlElement('w:rtl');pr.append(rtl)
  lang=OxmlElement('w:lang');lang.set(qn('w:bidi'),'fa-AF');pr.append(lang)
 return para
def page(title):doc.add_page_break();doc.add_heading(title,1)
def h(text):doc.add_heading(text,2)
def cite(para,n):
 author,title,venue,url=refs[n-1]
 marker=f'[[FN{len(notes)+1}]]';para.add_run(marker)
 notes.append((marker,f'{author}, "{title}," {venue}.',title,url))
def link(url):
 para=doc.add_paragraph();rid=para.part.relate_to(url,RT.HYPERLINK,is_external=True)
 elem=OxmlElement('w:hyperlink');elem.set(qn('r:id'),rid)
 r=OxmlElement('w:r');t=OxmlElement('w:t');t.text=url;r.append(t);elem.append(r);para._p.append(elem)
 for run in para.runs:run.font.size=Pt(10)
def table(rows,widths):
 t=doc.add_table(rows=0,cols=len(rows[0]));t.autofit=False
 for c,w in zip(t.columns,widths):c.width=Inches(w)
 for i,row in enumerate(rows):
  cells=t.add_row().cells
  for c,txt,w in zip(cells,row,widths):
   c.width=Inches(w);c.text=str(txt)
   for para in c.paragraphs:
    para.paragraph_format.space_after=Pt(4)
    for run in para.runs:run.font.size=Pt(10);run.bold=i==0
   borders=OxmlElement('w:tcBorders')
   for side in ['top','bottom','left','right']:
    b=OxmlElement('w:'+side);b.set(qn('w:val'),'single');b.set(qn('w:sz'),'4');b.set(qn('w:color'),'D9D9D9');borders.append(b)
   c._tc.get_or_add_tcPr().append(borders)
  no=OxmlElement('w:cantSplit');t.rows[-1]._tr.get_or_add_trPr().append(no)

fa('طرح پژوهش برای آماده‌سازی مقاله',True)
fa('محصل: مصباح‌الدین نوری — شمارهٔ محصلی: T01000692')
fa('استاد: عبدالمالک محمد — تاریخ: ۹ دسمبر ۲۰۲۶')
fa('موضوع انتخاب‌شده: اثر بخش‌های مختلف ضبط صدا بر اشتباه مدل و تصمیم ارجاع به بررسی انسانی',True)
fa('پروژهٔ فعلی آمادهٔ استفادهٔ آزمایشی است؛ اما صرف مقایسهٔ CNN و Wav2Vec2 برای ادعای نوآوری کافی نیست. برای مقاله، سؤال دقیق‌تری را انتخاب کردیم: آیا تغییر بخش چهارثانیه‌ای ضبط، نتیجهٔ مدل را عوض می‌کند و آیا این ناپایداری می‌تواند موارد نیازمند بررسی انسانی را نشان دهد؟')
fa('روش پیشنهادی',True)
fa('از آغاز، وسط و پایان هر ضبط، بخش‌های چهارثانیه‌ای می‌گیریم. پیش‌بینی‌های بخش‌های واقعاً متفاوت را مقایسه می‌کنیم. اگر نتیجه‌ها ناسازگار باشد، سیستم می‌تواند فایل را برای بررسی انسانی بفرستد. صداهای کوتاهی که فقط یک بخش دارند، سه مشاهدهٔ مستقل محسوب نمی‌شوند.')
fa('وضعیت واقعی',True)
fa('کد پژوهش و آزمایش ابتدایی آماده شده است. روی ۱۲۸ فایل بخش توسعه، Wav2Vec2 با یک بخش وسط ۷ خطا داشت؛ میانگین چند بخش ۴ خطا داشت. قاعدهٔ پیشنهادی ۸۰ فایل را پذیرفت و در آن‌ها خطا نداشت، ولی ۴۸ فایل را به بررسی انسانی فرستاد. یک روش سادهٔ انتخاب بر اساس نمره نیز در همین تعداد فایل خطا نداشت؛ پس برتری روش پیشنهادی هنوز ثابت نیست.')
fa('این سند طرح پژوهش و نتیجهٔ ابتدایی است، نه مقالهٔ نهایی آمادهٔ نشر. دانش تازهٔ مورد انتظار، شواهد دقیق دربارهٔ خطا، طول صدا و هزینهٔ تصمیم‌گیری است. نمی‌توانیم نوآوری جهانی، نتیجهٔ بهتر یا پذیرش مقاله را پیش از آزمایش کامل تضمین کنیم.')

page('1. Research question and contribution')
p('Candidate title: Temporal-Window Stability and Selective Review in English Audio Deepfake Detection: A Paired Evaluation of a CNN and Frozen Wav2Vec2 Features')
p('Primary question: does variation across distinct temporal crops provide useful information for selective human review beyond ordinary classifier-score margin, when coverage is matched and recording duration is controlled?')
h('What the study would contribute')
p('An auditable paired-recording study of crop sensitivity, duration-dependent review coverage and the error/coverage/latency trade-off of two existing classifiers. The proposed review rule is a simple research baseline. Neither multi-crop averaging, pretrained detection nor abstention is claimed as a first invention.')
h('Closest work and overlap')
q=p('Müller et al. already study preprocessing and duration effects. Pascu et al. already study frozen speech representations and reliability. These precedents rule out broad claims that either topic is new.');cite(q,1);cite(q,2)
q=p('Corruption robustness and silence/padding shortcuts are also studied. They motivate checking nuisance effects, but do not establish a silence shortcut in our own models.');cite(q,3);cite(q,4)
q=p('XMAD already establishes the domain-shift benchmark, and selective classification already has a literature. Our proposal must earn its value through a controlled application-specific finding rather than a renamed known technique.');cite(q,5);cite(q,6)
p('The current search establishes related work, not exhaustive novelty. An additional targeted search is required before selecting a journal or claiming a unique contribution.')

page('2. Implemented method and measurement rules')
p('Keep the trained checkpoints fixed. Obtain start, center and end windows using the same 16 kHz mono, four-second crop/repeat convention. The center score uses the original load_audio function unchanged. Deduplicate identical windows before inference and score averaging.')
p('Let p(v) be each unique window\'s Fake score. Mean score is the average across unique windows. Stability range is max p(v) minus min p(v). A raw score of at least 0.5 predicts Fake. These scores are not calibrated probabilities of correctness.')
p('The candidate stability rule accepts a recording only when at least two distinct windows exist, all window labels agree and the range is at most a fixed cutoff. Other recordings are referred for review. Overlapping crops are correlated observations, not independent votes or independent samples.')
table([['Comparator / ablation','Purpose'],['Center-window baseline','Preserve existing prediction behavior'],['Unique-window mean, no review','Separate averaging from abstention'],['Score-margin review on center scores','Check a simpler, cheaper selector'],['Score-margin review on mean scores','Use the same views to isolate selector benefit'],['Stability review','Test whether crop disagreement adds information'],['Short / long duration groups','Expose exclusion caused by missing distinct windows']],[2.55,3.95])
p('Report error among accepted recordings together with coverage, accepted counts, class-specific review rates and errors per all genuine/fake recordings. If no recordings are accepted, conditional error is undefined, not zero. Compare policies at matched coverage, with a label-independent tie rule. A method that rejects everything is not a successful detector.')
p('The pilot compares 64 complete real/fake source pairs, selected uniformly with seed 42, without selecting examples for correctness or duration. The pilot has 31 speaker IDs. Pair and speaker dependence must be retained in later analyses.')

page('3. Completed development pilot: limited evidence')
p('Measured on 128 development recordings (64 Real, 64 Fake), using the existing seed-42 full-data checkpoints. This subset is familiar-domain development data used in model selection, not an independent test. No new training ran. The four new research tests and four existing preparation tests pass.')
rows=[['Model / policy','Accepted / total','Coverage','Accepted errors']]
for model in ['cnn','transfer']:
 for rule in ['center','all','stability']:
  r=next(x for x in metrics if x['model']==model and x['rule']==rule and (rule!='stability' or x['cutoff']==.2))
  rows.append([('CNN' if model=='cnn' else 'Wav2Vec2')+' / '+dict(center='center',all='mean',stability='stability <= 0.2')[rule],f"{r['accepted']} / {r['recordings']}",f"{100*r['coverage']:.2f}%",str(round(r['accepted_error']*r['accepted']))])
table(rows,[2.55,1.25,1.15,1.55])
h('Required comparison: ordinary score margin')
p('At matched accepted counts, both center-score margin and mean-score margin also produce zero accepted errors for both models in this small pilot. Therefore the pilot does not demonstrate an incremental advantage for crop stability over a simpler confidence-ranking baseline. Averaging reduces Wav2Vec2 errors here, but that is only a descriptive development-subset result.')
p('Twenty-three recordings have fewer than two unique windows. The stability policy necessarily reviews them. Its reported coverage must therefore be analyzed by duration and class. For Wav2Vec2, 80 recordings are accepted and 48 are reviewed at the shown cutoff; zero error on the accepted subset is not 100% performance on all 128 recordings.')
p('The original grid specification was recorded before scoring this pilot. Matched-coverage comparator analysis was added afterward and is explicitly labeled post-pilot exploratory analysis. It did not use labels to rank acceptance, but it must not be described as prospectively preregistered.')

page('4. Experimental plan before a publication claim')
table([['Stage','Action / completion criterion'],['Development analysis','Run the full development split with fixed methods, duration strata and matched-coverage controls. Choose policy settings on development only.'],['Lock the protocol','Record code, hashes, thresholds, eligible durations, primary endpoints and planned comparisons before independent evaluation.'],['Existing test sets','Reuse only with an explicit statement that their original results have already been inspected. Further results are exploratory, not a newly untouched test.'],['New independent test','Acquire an appropriate English external test with lawful access. Check source/speaker/recording overlap and suitability before viewing model results. No such new test was downloaded in this step.'],['Uncertainty and repeats','Use paired comparisons and speaker-cluster resampling. Three cross-domain speakers cannot support broad population conclusions. If models are retrained, use multiple training seeds.'],['Cost and ablations','Measure warm batch-one latency with the same hardware and IO definition. Evaluate center, averaging and review separately. Report short-file coverage losses.'],['Decision','Claim a benefit only if it persists versus simpler policies at matched coverage and on independent data. Otherwise present a limitation or negative finding.']],[1.45,5.05])
p('Primary endpoint proposal: accepted-set error difference versus the best specified score-margin comparator at matched coverage, with genuine-voice false alarms and class-specific review rates. Any target coverage or error constraint must be selected using development data and then locked; the pilot cutoff of 0.2 is not a validated operating guarantee.')
p('A defensible paper can report a reproducible negative or diagnostic finding, but a small development pilot alone is insufficient to assert publishable new knowledge. Journal fit and acceptance depend on the completed evidence and review.')

page('5. Manuscript structure and reproducibility')
table([['Paper section','What to write'],['Introduction','Concrete risk: confidently flagging genuine speech. State the crop-stability research question.'],['Related work','Use the 15-paper review plus the close precedents cited here. Explain overlap and exact scope.'],['Methods','Frozen models, deduplicated windows, averaging, review policy, matched-coverage controls and duration strata.'],['Experimental setup','Data provenance, speaker/source pairing, fixed thresholds, hardware and prior test exposure.'],['Results','Separate development exploration, existing tests and genuinely independent evaluation. Include errors, review rates, latency and uncertainty.'],['Discussion / ethics','Explain failure modes, correlated crops, short-recording exclusions, uncalibrated scores and human-review workload.'],['Conclusion','State only the finding supported by the final study. Do not promise universal authenticity detection.']],[1.55,4.95])
p('Code: voice_detection/window_research.py. Tests: tests/test_window_research.py. Pilot specification and scores: artifacts/research/window_dev_pilot_20261209. Post-pilot comparisons: post_pilot_comparators.json. The web app and its prediction policy were not changed.')
p('Run another pilot in a new output directory:')
p('.\\.venv-gpu\\Scripts\\python.exe -m voice_detection.window_research --pairs 64 --output artifacts/research/another_dev_pilot')
p('For the full prepared development split, use --pairs 2725 and a new output directory. This reads development data only. It neither retrains nor overwrites the completed models. Do not present development metrics as held-out publication performance.')
p('The next concrete task is the full development study and protocol lock. An independent external evaluation remains necessary before a method-improvement claim. The prepared document is a research proposal with measured pilot evidence, not a completed journal manuscript.')

page('6. Verified source links')
for n,(author,title,venue,url) in enumerate(refs,1):
 p(f'{n}. {author}. {title}. {venue}.');link(url)
p('Sources checked 9 December 2026. This targeted search does not certify worldwide novelty. Local pilot results are generated from saved checkpoints and the prepared development manifest, not taken from the cited publications.')

doc.core_properties.author='Mesbahuddin Noori'
doc.core_properties.title='Publication Research Plan and Development Pilot'
draft=ROOT/'tmp/publication_plan_draft.docx';doc.save(draft)
for marker,text,title,url in notes:
 nextfile=ROOT/'tmp/publication_plan_next.docx'
 insert_note(str(draft),str(nextfile),'footnote',marker,text,link_text=title,link_url=url)
 nextfile.replace(draft)
final=OUT/'VoiceCheck_Publication_Research_Plan.docx';shutil.copyfile(draft,final)
(OUT/'راهنمای_ساده.txt').write_text('''موضوع پژوهش آماده شد: اثر بخش‌های مختلف صدا بر خطای تشخیص و ارجاع موارد ناپایدار به بررسی انسانی.
فایل Word شامل توضیح دری، سؤال پژوهش، روش، آزمایش ابتدایی، محدودیت‌ها، ساختار مقاله و منابع است.
آزمایش ابتدایی روی ۱۲۸ فایل بخش توسعه اجرا شده؛ نتیجهٔ نشر یا تعمیم واقعی هنوز ثابت نشده است.
Wav2Vec2: بخش وسط ۷ خطا؛ میانگین چند بخش ۴ خطا.
قاعدهٔ بررسی انسانی: ۸۰ فایل پذیرفته و ۴۸ فایل ارجاع داده شد؛ میان فایل‌های پذیرفته خطا نبود.
روش سادهٔ رتبه‌بندی نمره نیز در همین تعداد فایل خطا نداشت؛ پس برتری روش جدید ثابت نیست.
مدل‌های قبلی و تصمیم سایت تغییر نکرده است.
قدم بعد: آزمایش کامل توسعه، ثابت‌کردن پروتکل و تست مستقل تازه.
''',encoding='utf-8')
print(final)
