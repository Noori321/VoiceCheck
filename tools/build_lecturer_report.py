"""Build the student's progress report using the lecturer's supplied cover layout."""
from pathlib import Path
import csv
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tmp/doc_deps'))
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.style import WD_STYLE_TYPE

SKILL = Path('C:/Users/Admin2/.codex/plugins/cache/openai-primary-runtime/documents/26.1209.11451/skills/documents')
sys.path.insert(0, str(SKILL/'scripts'))
from insert_note import insert_note

OUT = ROOT/'output/lecturer_report'
OUT.mkdir(parents=True, exist_ok=True)
STUDY = ROOT/'artifacts/research/window_dev_full_20261209'
analysis = json.loads((STUDY/'analysis.json').read_text())
web = json.loads((STUDY/'website_policy.json').read_text())
splits = json.loads((ROOT/'artifacts/xmad_en/manifests/summary.json').read_text())['splits']
with (ROOT/'output/submission/evidence/final_metrics.csv').open(newline='') as f:
    original = list(csv.DictReader(f))
catalog = {p['id']: p for p in json.loads((ROOT/'output/literature_review/papers_catalog.json').read_text())}

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Inches(8.2677), Inches(11.6929)
sec.top_margin = sec.bottom_margin = Inches(.85)
sec.left_margin = sec.right_margin = Inches(.9)
sec.header_distance = sec.footer_distance = Inches(.4)
sec.different_first_page_header_footer = True
for name in ['Normal', 'Title', 'Heading 1', 'Heading 2', 'Footer', 'Caption']:
    style = doc.styles[name]
    style.font.name = 'Times New Roman'
    style.font.color.rgb = RGBColor(0, 0, 0)
    font = style.element.get_or_add_rPr().get_or_add_rFonts()
    for attribute in ['ascii', 'hAnsi', 'cs', 'eastAsia']:
        font.set(qn('w:'+attribute), 'Times New Roman')
    for attribute in ['asciiTheme', 'hAnsiTheme', 'cstheme', 'eastAsiaTheme']:
        font.attrib.pop(qn('w:'+attribute), None)
doc.styles['Normal'].font.size = Pt(12)
doc.styles['Normal'].paragraph_format.line_spacing = 1.1
doc.styles['Normal'].paragraph_format.space_after = Pt(6)
for name, size in [('Title', 19), ('Heading 1', 15), ('Heading 2', 12)]:
    doc.styles[name].font.size = Pt(size)
    doc.styles[name].font.bold = True
    doc.styles[name].paragraph_format.keep_with_next = True
    doc.styles[name].paragraph_format.space_before = Pt(11)
    doc.styles[name].paragraph_format.space_after = Pt(6)
for border in doc.styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):
    border.set(qn('w:val'), 'nil')
for name, size in [('Footnote Text', 9), ('Footnote Reference', 9)]:
    if name not in doc.styles:
        doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH if name.endswith('Text') else WD_STYLE_TYPE.CHARACTER)
    doc.styles[name].font.name = 'Times New Roman'
    doc.styles[name].font.size = Pt(size)
    if name.endswith('Text'):
        doc.styles[name].paragraph_format.line_spacing = 1
        doc.styles[name].paragraph_format.space_after = Pt(3)
footer = sec.footer.paragraphs[0]
footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
field = OxmlElement('w:fldSimple'); field.set(qn('w:instr'), 'PAGE')
footer._p.append(field)

notes = []
def para(text, style=None):
    p = doc.add_paragraph(text, style)
    p.paragraph_format.widow_control = True
    return p

def heading(text, level=1):
    return doc.add_heading(text, level)

def page(title):
    doc.add_page_break()
    heading(title)

def cite(p, identity, locator):
    source = catalog[identity]
    marker = f'[[SOURCE_{len(notes)+1}]]'
    p.add_run(marker)
    notes.append((marker, f"{source['authors']}, \"{source['title']},\" {source['venue']}, {locator}.", source['title'], source['url']))

def table(headers, rows, widths=None, size=10.5):
    t = doc.add_table(rows=1, cols=len(headers))
    t.autofit = False
    if widths:
        for col, width in zip(t.columns, widths): col.width = Inches(width)
    for c, value in zip(t.rows[0].cells, headers): c.text = str(value)
    for row in rows:
        for c, value in zip(t.add_row().cells, row): c.text = str(value)
    for i, row in enumerate(t.rows):
        if widths:
            for c, width in zip(row.cells, widths): c.width = Inches(width)
        trpr = row._tr.get_or_add_trPr()
        no_split = OxmlElement('w:cantSplit'); trpr.append(no_split)
        if i == 0:
            repeat = OxmlElement('w:tblHeader'); trpr.append(repeat)
        for c in row.cells:
            pr = c._tc.get_or_add_tcPr()
            borders = OxmlElement('w:tcBorders')
            for edge in ['top', 'left', 'bottom', 'right']:
                b = OxmlElement('w:'+edge)
                for key, value in [('val','single'), ('sz','4'), ('color','D9D9D9')]: b.set(qn('w:'+key), value)
                borders.append(b)
            pr.append(borders)
            margins = OxmlElement('w:tcMar')
            for edge in ['top', 'bottom', 'left', 'right']:
                m = OxmlElement('w:'+edge); m.set(qn('w:w'), '75'); m.set(qn('w:type'), 'dxa'); margins.append(m)
            pr.append(margins)
            if i == 0:
                shade = OxmlElement('w:shd'); shade.set(qn('w:fill'), 'EFEFEF'); pr.append(shade)
            for p in c.paragraphs:
                p.paragraph_format.space_after = Pt(2)
                p.paragraph_format.line_spacing = 1
                for r in p.runs:
                    r.font.name = 'Times New Roman'; r.font.size = Pt(size); r.bold = i == 0
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return t

def small(text):
    p = para(text)
    p.paragraph_format.line_spacing = 1
    for r in p.runs: r.font.size = Pt(9.5)
    return p

def cover(text, size, before=0, after=0, bold=False):
    p = para(text)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.1
    for r in p.runs: r.font.size = Pt(size); r.bold = bold
    return p

# Cover follows the institution / department / title / submitted-by / date pattern.
cover('Afghan International Islamic University', 20, before=92, after=18)
cover('Department of Artificial Intelligence', 18, after=62)
cover('Does Temporal Window Aggregation Improve\nAI-Generated Speech Detection?', 20, after=12)
cover('An Evaluation of Accuracy, Review Coverage,\nand Computational Cost', 15, after=36)
cover('Submitted by', 14, after=12)
cover('Mesbahuddin Noori', 18, after=8)
cover('Student ID: T01000692', 12, after=24)
cover('Submitted to\nAbdulmalik Mohammed', 14, after=12)
cover('Deep Learning Project Progress Report', 12, after=40)
cover('Date of report: December 10, 2026', 12)

page('1. Project Overview')
para('I developed VoiceCheck, a deep learning prototype that accepts a speech recording and predicts whether it is real or AI-generated. The project belongs to the Security domain. Its intended users are people who need an initial check of a suspicious recording, such as a student, a researcher or a person reviewing an online voice message.')
heading('Problem statement', 2)
para('A recording can sound natural and still be generated by a speech synthesis system. Listening alone is therefore not a sufficient basis for verification. A detector can help with an initial assessment, but an incorrect Fake label can also cause harm when the recording is genuine. My aim is to study the detector\'s errors and limitations, rather than present its output as proof of authenticity.')
heading('Project objectives', 2)
para('The first objective was to implement a CNN baseline and a transfer-learning model using pretrained Wav2Vec2 features. The second was to compare their accuracy, precision, recall, F1-score, confusion matrices, AUC and processing time. The third was to provide a simple Django application for uploading and analysing speech.')
para('After completing the initial comparison, I extended the project to examine different parts of the same recording. The main question is whether averaging the predictions from the start, centre and end improves detection enough to justify the extra computation. I also examine whether disagreement between these parts is useful for deciding when the system should request human review.')
heading('Current scope', 2)
para('The current experiments use the English part of XMAD-Bench. Wav2Vec2 is the primary model for the temporal-window study, while the CNN is a secondary comparison. I have completed model training, the initial test evaluation, the web prototype and a full development-set window experiment. Evaluation of the final window method on a new independent dataset remains to be done.')

page('2. Related Work and Research Direction')
p = para('WaveFake provides generated speech from several synthesis architectures and evaluates detection methods. It shows why a detector should be tested on more than one type of generated speech. The dataset used in my project is different, but the same issue is relevant: good results on one generator do not establish reliable performance on another.')
cite(p, 'P04', 'abstract and evaluation')
p = para('Müller and colleagues studied whether audio deepfake detectors generalise. Their results show that preprocessing and evaluation conditions matter, and that performance can decrease substantially outside the original benchmark. This is directly relevant to my project because the CNN performs very well on the in-domain test but poorly on the cross-domain test.')
cite(p, 'P10', 'abstract and generalisation experiments')
p = para('XMAD-Bench was designed to evaluate changes in speakers, audio sources and speech generators. I selected its English portion so that I could examine both in-domain and cross-domain results within the available computing resources.')
cite(p, 'P13', 'abstract and dataset construction')
heading('Research question', 2)
para('For a fixed, already-trained detector, does combining distinct temporal windows reduce classification error compared with using only the centre window? If unstable predictions are sent for human review, does that selection work better than a simpler rule based on the score\'s distance from 0.5?')
heading('What this project can contribute', 2)
para('The intended contribution is a controlled analysis of the trade-off between error, automatic coverage and computational cost. I do not claim that temporal averaging or requesting human review is a new idea. The value of the study depends on whether the experiments reveal a useful, reproducible result beyond the simpler controls. The current development results do not yet establish that advantage.')
para('The Django application demonstrates how these choices affect a user-facing prototype. The application itself is a project deliverable; the research evidence comes from the experiments and their analysis.')

page('3. Dataset and Preparation')
para('The downloaded English subset contains 136,058 recordings. I used the dataset\'s genuine and generated recordings; I did not generate the synthetic speech myself. The original dataset paper and metadata document how those samples were produced. Each manifest preserves the recording path, label, source pair and speaker identifier.')
rows = []
for key, label in [('train','Training'), ('dev','Development'), ('test_id','In-domain test'), ('test_ood','Cross-domain test')]:
    s = splits[key]
    rows.append([label, f"{s['recordings']:,}", f"{s['real']:,}", f"{s['fake']:,}", s['speakers']])
table(['Subset','Recordings','Real','Fake','Speakers'], rows, [2.05,1.15,1.1,1.1,1.05])
heading('Split policy', 2)
para('The official CommonVoice training partition was divided into training and development subsets by speaker, using seed 42. The official CommonVoice validation partition was retained as the in-domain test. English M-AILABS recordings were retained as the cross-domain test. The file eval.csv is an alias of the cross-domain test manifest and is not an additional test set.')
para('The preparation audit found no overlap of speaker identifiers, paths or source pairs across these splits, and no exact duplicate preprocessed inputs. These checks do not prove the absence of all possible source overlap or pretraining exposure. The cross-domain test has only three speaker identifiers, which limits speaker-level generalisation claims.')
heading('Audio preprocessing', 2)
para('Audio is converted to one channel and resampled to 16,000 Hz. Each model input contains four seconds, or 64,000 samples. The original baseline uses the centre of a longer recording. Shorter recordings are repeated to fill the input. Training and baseline evaluation use this same convention.')
para('For the temporal study, I extract start, centre and end windows. Exactly identical waveform inputs are counted only once. This matters for recordings of four seconds or less: repeating the same audio does not provide three independent observations.')
small('Preparation evidence: artifacts/xmad_en/manifests/summary.json. Speaker counts refer to metadata identifiers, not a claim that every identity has been independently verified.')

page('4. Models and Temporal-Window Method')
heading('CNN baseline', 2)
para('The CNN converts the waveform to a normalised log-mel spectrogram with 64 mel bands. It uses three convolution blocks with 16, 32 and 64 channels, followed by global pooling, dropout and a two-class output. This model learns from the project training data without a pretrained speech backbone.')
heading('Wav2Vec2 transfer learning', 2)
p = para('Wav2Vec2 provides speech representations learned during pretraining. In this implementation, I freeze the WAV2VEC2_BASE backbone and train a small classification head. The mean and standard deviation of its last-layer features form a 1,536-dimensional vector, which is passed to a 128-unit hidden layer and a two-class output. I therefore use pretrained features; I do not fine-tune the whole backbone.')
cite(p, 'P02', 'abstract and model description')
para('Training was completed on an NVIDIA RTX 3050 Laptop GPU with 4 GB memory. The CNN ran for seven epochs and its best checkpoint was at epoch two. The transfer model ran for ten epochs and its best checkpoint was at epoch five. Both were selected using development performance. The original configuration allowed up to twenty epochs; it does not mean that twenty were completed.')
heading('Combining temporal windows', 2)
para('For each distinct window, the model returns a Fake score between zero and one. The combined score is the arithmetic mean of the distinct-window scores. A score of at least 0.5 produces the raw label Fake; a lower score produces Real. These are uncalibrated model outputs, not the probability that the answer is correct.')
heading('Human-review rules and controls', 2)
para('The research stability rule accepts a recording automatically only when at least two distinct windows are available, all window labels agree and their score range does not exceed the selected cutoff. Cutoffs were fixed before the full development experiment. The comparison also includes centre-score and mean-score margin rules at the same accepted recording counts, without using labels to select them.')
para('The website additionally requests review when the combined score is between 40% and 60%, or when a sampled window is silent. These display rules are experimental. They do not imply that a person has reviewed the recording or that an accepted prediction is certainly correct.')

page('5. Implementation and Web Demonstration')
para('VoiceCheck uses PyTorch and torchaudio for the models, and Django for the upload interface. A user selects Wav2Vec2, the CNN or both models, chooses the analysis method and uploads a WAV, FLAC or OGG recording. The current interface accepts files up to 10 MB and recordings from 0.1 to 60 seconds.')
para('In multi-window mode, the result shows the available windows, their Fake scores, the combined raw label and any reason for human review. A duplicate window shares its existing score instead of receiving another vote. The interface also shows the centre-window result for comparison. Selecting both models produces separate results; it does not average the CNN and Wav2Vec2 outputs.')
table(['Code or folder','Role in the project'], [
    ['voice_detection/audio.py','Loads, resamples and extracts audio windows; checks silence and duplicate inputs.'],
    ['voice_detection/models.py','Defines the spectrogram CNN and frozen Wav2Vec2 classifier.'],
    ['voice_detection/pipeline.py','Training, checkpoint loading and baseline evaluation.'],
    ['voice_detection/window_research.py','Scores the temporal windows and evaluates research review rules.'],
    ['detector/','Upload validation, prediction service, web views and HTML template.'],
    ['webapp/ and manage.py','Django configuration and server entry point.'],
    ['artifacts/','Dataset manifests, saved checkpoints and experiment results.'],
    ['tools/analyze_window_study.py','Compares errors, coverage, duration groups and paired uncertainty.'],
], [2.55,3.9], size=10.5)
heading('Running the current prototype', 2)
para('From the project folder in PowerShell, the server can be started with:')
small('.\\.venv-gpu\\Scripts\\python.exe manage.py runserver 127.0.0.1:8000')
para('The local interface is then available at http://127.0.0.1:8000/. For the demonstration, I will show a genuine sample, a generated sample and a case that needs review. The saved models can run the demonstration without retraining.')
para('The application is a local research prototype. GPU training and research timings are separate from the web service, which currently performs inference on the CPU. A Dockerfile is available, but container execution is not reported as verified in this report.')

page('6. Initial Held-Out Test Results')
para('The initial evaluation used the saved centre-window classifiers with a fixed decision threshold of 0.5. Fake is the positive class. Precision measures how many Fake predictions are actually fake; recall measures how many fake recordings are detected. F1 combines these two measures, while AUC evaluates score ranking across thresholds.')
headers = ['Test / model','Accuracy %','Precision %','Recall %','F1 %','AUC']
rows = []
for r in original:
    name = ('In-domain' if r['domain']=='in_domain' else 'Cross-domain')+' / '+('CNN' if r['model']=='cnn' else 'Wav2Vec2')
    rows.append([name]+[f"{float(r[k])*100:.2f}" for k in ['accuracy','precision','recall','f1']]+[f"{float(r['roc_auc']):.4f}"])
table(headers, rows, [2.05,.9,.95,.85,.8,.95], size=10)
para('The in-domain test contains 21,368 recordings and the cross-domain test contains 39,690. The CNN has the higher in-domain accuracy, but its accuracy falls to 52.89% on the cross-domain set. Wav2Vec2 reaches 68.66% on that set. Neither result supports reliable detection of arbitrary recordings from outside the dataset.')
heading('Confusion matrices for Wav2Vec2', 2)
table(['Test','Actual class','Predicted Real','Predicted Fake'], [
    ['In-domain','Real',10480,204], ['', 'Fake',451,10233],
    ['Cross-domain','Real',10250,9595], ['', 'Fake',2843,17002],
], [1.65,1.1,1.7,2.05])
heading('Processing time', 2)
para('The original warm batch-one GPU inference means were 12.03 ms for the CNN and 32.22 ms for Wav2Vec2 on the in-domain test, and 11.44 ms and 32.07 ms on the cross-domain test. These inference timings are not the time taken by a complete web upload request.')
para('These test results were examined before the temporal-window study was designed. They are useful evidence of the original models\' limitations, but reusing them to develop the new method would not create a new untouched test.')
small('Evidence: artifacts/runs/20261205_101420_772501/reports; AUC and metric checks are saved in output/submission/evidence/final_metrics.csv.')

page('7. Full Development Temporal-Window Results')
para('On December 9, 2026, I evaluated all 5,450 development recordings without changing the trained model weights. The design was recorded after a 128-recording pilot but before the full development scoring. It was not an external preregistration. The development set was also used to select the model checkpoints, so this is an exploratory comparison.')
rows = []
for model, title in [('transfer','Wav2Vec2'), ('cnn','CNN')]:
    for method, label in [('center','Centre only'), ('mean','Window mean')]:
        r = analysis['models'][model][method]
        rows.append([title, label, f"{r['accepted_accuracy']*100:.2f}", r['errors'], f"{r['f1_fake']*100:.2f}"])
table(['Model','Method','Accuracy %','Errors','Fake F1 %'], rows, [1.15,1.85,1.2,.95,1.35])
para('For Wav2Vec2, averaging corrected 33 previously incorrect predictions but introduced 26 new errors. The net reduction was seven errors. Genuine recordings incorrectly labelled Fake increased from 47 to 50, while missed fake recordings decreased from 74 to 64. The small improvement in overall accuracy therefore does not mean that every kind of error improved.')
para('The speaker-cluster bootstrap interval for the change in balanced error was -0.541 to +0.247 percentage points at 95%. Since this interval includes zero, the experiment does not establish a clear improvement. The estimate is conditional on one selected checkpoint and does not measure variation across training runs.')
heading('Review selection at equal coverage', 2)
table(['Rule','Automatically accepted','Errors among accepted'], [
    ['Window stability, cutoff 0.2','3,755 (68.90%)',12],
    ['Centre-score margin, same count','3,755 (68.90%)',3],
    ['Mean-score margin, same count','3,755 (68.90%)',3],
], [2.9,1.75,1.85])
para('The stability rule performed worse than the simpler margin controls at equal accepted counts. I therefore cannot present this rule as an improved selection method. The margin controls rank this cohort\'s scores; practical deployment would require a separately fixed threshold.')
para('Replaying the actual website rules with saved GPU scores accepted 3,754 recordings, with 11 errors, and requested review for 1,696. The 99.71% accuracy applies only to the accepted subset. No human-review outcome is assumed. All 1,071 recordings of at most four seconds lacked distinct windows and were flagged for review.')
para('Mean warm GPU loading-plus-inference time increased from 30.9 ms for the centre window to 81.1 ms for multiple windows. The timing includes audio loading and reuses duplicate windows; it is a separate measurement from the earlier pure-inference results.')

page('8. Ethics, Limitations and Remaining Work')
heading('Privacy and responsible use', 2)
para('Voice recordings can contain personal information. The upload route processes a recording for the current request and does not deliberately save it as a project audio file. Django may use temporary upload storage for larger files, so this should not be described as a guarantee that nothing is ever written to disk. A public deployment would need appropriate storage controls, retention rules and user consent.')
para('The output should be used as an initial assessment. A genuine speaker may be incorrectly labelled Fake, and generated speech may be labelled Real. The interface therefore displays raw scores, limitations and review reasons. It should not be used alone to accuse a person, decide a disciplinary case or establish that a recording is authentic.')
heading('Limits of the current evidence', 2)
para('The experiments cover English recordings, known dataset conditions and one training seed. They do not establish performance for Dari or Pashto, unseen generators, telephone audio, background noise or all recording devices. Overlapping windows are correlated, and short clips may provide only one distinct input. Frozen pretrained features also have a different learning history from the CNN.')
para('The cross-domain speaker sample is small. Existing test scores have already been inspected, and the full window analysis uses development data. For these reasons, I regard the present findings as a project progress result rather than final evidence for a publication claim.')
heading('Next steps', 2)
para('I will first keep the primary comparison and review cutoffs fixed. I will then select a suitable external English test set and check source, speaker and recording overlap before scoring it. The next evaluation should report class-specific errors, automatic coverage, paired uncertainty and computational cost, including the simple margin controls. I will report a null or negative result if the independent data does not show a benefit.')
para('The introduction, related work and implementation sections can be developed from the completed work. The final results, abstract and publication claim should be settled after independent evaluation. At present, the main finding is that temporal averaging gives a small development-set change at additional cost, while the tested stability rule does not outperform simpler controls.')
heading('Presentation plan', 2)
para('For a 10-12 minute presentation, I plan to explain the problem and data, describe the two models, show the original test results and temporal experiment, and run a short web demonstration. The submitted brief refers both to a Week 7 presentation and to a Week 6 demo; the actual presentation date should be confirmed with the lecturer.')

doc.core_properties.author = 'Mesbahuddin Noori'
doc.core_properties.title = 'Does Temporal Window Aggregation Improve AI-Generated Speech Detection?'
doc.core_properties.subject = 'Deep Learning Project Progress Report'
doc.core_properties.keywords = 'audio deepfake detection, Wav2Vec2, CNN, temporal windows, Django'
draft = OUT/'report_without_notes.docx'
doc.save(draft)
current = draft
for i,(marker,text,link_text,url) in enumerate(notes, start=1):
    target = OUT/f'notes_stage_{i}.docx'
    insert_note(str(current), str(target), 'footnote', marker, text, link_text=link_text, link_url=url)
    current = target
final = OUT/'VoiceCheck_Project_Report_Mesbahuddin_Noori.docx'
final.write_bytes(current.read_bytes())
# Keep intermediate authoring files out of the deliverable directory.
work = ROOT/'tmp/lecturer_report_build'; work.mkdir(parents=True, exist_ok=True)
for path in [draft]+list(OUT.glob('notes_stage_*.docx')):
    (work/path.name).write_bytes(path.read_bytes()); path.unlink()
print(final)
