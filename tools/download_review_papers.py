"""Download openly accessible author/publisher PDFs for the focused review."""
from pathlib import Path
import urllib.request
import json
import time
import hashlib
from concurrent.futures import ThreadPoolExecutor
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/literature_review'
PDF=OUT/'papers'
PDF.mkdir(parents=True,exist_ok=True)
papers=[
 dict(id='P01',year=2019,short='ASVspoof2019',title='ASVspoof 2019: Future Horizons in Spoofed and Fake Audio Detection',authors='Massimiliano Todisco, Xin Wang, Ville Vestman, Md. Sahidullah, Héctor Delgado, Andreas Nautsch, Junichi Yamagishi, Nicholas Evans, Tomi H. Kinnunen, and Kong Aik Lee',venue='Interspeech 2019, 1008-1012',doi='10.21437/Interspeech.2019-2249',url='https://www.isca-archive.org/interspeech_2019/todisco19_interspeech.html',pdf='https://www.isca-archive.org/interspeech_2019/todisco19_interspeech.pdf'),
 dict(id='P02',year=2020,short='Wav2Vec2',title='wav2vec 2.0: A Framework for Self-Supervised Learning of Speech Representations',authors='Alexei Baevski, Yuhao Zhou, Abdelrahman Mohamed, and Michael Auli',venue='Advances in Neural Information Processing Systems 33 (NeurIPS 2020)',doi='10.48550/arXiv.2006.11477',url='https://proceedings.neurips.cc/paper/2020/hash/92d1e1eb1cd6f9fba3227870bb6d7f07-Abstract.html',pdf='https://arxiv.org/pdf/2006.11477'),
 dict(id='P03',year=2021,short='RawNet2',title='End-to-end anti-spoofing with RawNet2',authors='Hemlata Tak, Jose Patino, Massimiliano Todisco, Andreas Nautsch, Nicholas Evans, and Anthony Larcher',venue='ICASSP 2021; open author manuscript',doi='10.48550/arXiv.2011.01108',url='https://arxiv.org/abs/2011.01108',pdf='https://arxiv.org/pdf/2011.01108'),
 dict(id='P04',year=2021,short='WaveFake',title='WaveFake: A Data Set to Facilitate Audio Deepfake Detection',authors='Joel Frank and Lea Schönherr',venue='NeurIPS Datasets and Benchmarks 2021; open author manuscript',doi='10.48550/arXiv.2111.02813',url='https://arxiv.org/abs/2111.02813',pdf='https://arxiv.org/pdf/2111.02813'),
 dict(id='P05',year=2021,short='FakeAVCeleb',title='FakeAVCeleb: A Novel Audio-Video Multimodal Deepfake Dataset',authors='Hasam Khalid, Shahroz Tariq, Minha Kim, and Simon S. Woo',venue='NeurIPS Datasets and Benchmarks 2021; revised author manuscript 2022',doi='10.48550/arXiv.2108.05080',url='https://arxiv.org/abs/2108.05080',pdf='https://arxiv.org/pdf/2108.05080'),
 dict(id='P06',year=2022,short='AASIST',title='AASIST: Audio Anti-Spoofing using Integrated Spectro-Temporal Graph Attention Networks',authors='Jee-weon Jung, Hee-Soo Heo, Hemlata Tak, Hye-jin Shim, Joon Son Chung, Bong-Jin Lee, Ha-Jin Yu, and Nicholas Evans',venue='ICASSP 2022; author preprint first posted 2021',doi='10.48550/arXiv.2110.01200',url='https://arxiv.org/abs/2110.01200',pdf='https://arxiv.org/pdf/2110.01200'),
 dict(id='P07',year=2022,short='RawBoost',title='RawBoost: A Raw Data Boosting and Augmentation Method applied to Automatic Speaker Verification Anti-Spoofing',authors='Hemlata Tak, Madhu Kamble, Jose Patino, Massimiliano Todisco, and Nicholas Evans',venue='ICASSP 2022; author preprint first posted 2021',doi='10.48550/arXiv.2111.04433',url='https://arxiv.org/abs/2111.04433',pdf='https://arxiv.org/pdf/2111.04433'),
 dict(id='P08',year=2022,short='SSL_Augmentation',title='Automatic Speaker Verification Spoofing and Deepfake Detection Using Wav2vec 2.0 and Data Augmentation',authors='Hemlata Tak, Massimiliano Todisco, Xin Wang, Jee-weon Jung, Junichi Yamagishi, and Nicholas Evans',venue='The Speaker and Language Recognition Workshop (Odyssey 2022), 112-119',doi='10.21437/Odyssey.2022-16',url='https://www.isca-archive.org/odyssey_2022/tak22_odyssey.html',pdf='https://www.isca-archive.org/odyssey_2022/tak22_odyssey.pdf'),
 dict(id='P09',year=2022,short='Vicomtech',title='The Vicomtech Audio Deepfake Detection System based on Wav2Vec2 for the 2022 ADD Challenge',authors='Juan M. Martín-Doñas and Aitor Álvarez',venue='ICASSP 2022; open author manuscript',doi='10.48550/arXiv.2203.01573',url='https://arxiv.org/abs/2203.01573',pdf='https://arxiv.org/pdf/2203.01573'),
 dict(id='P10',year=2022,short='Generalization',title='Does Audio Deepfake Detection Generalize?',authors='Nicolas Müller, Pavel Czempin, Franziska Dieckmann, Adam Froghyar, and Konstantin Böttinger',venue='Interspeech 2022',doi='',url='https://www.isca-archive.org/interspeech_2022/muller22_interspeech.html',pdf='https://www.isca-archive.org/interspeech_2022/muller22_interspeech.pdf'),
 dict(id='P11',year=2023,short='ASVspoof2021_Analysis',title='ASVspoof 2021: Towards Spoofed and Deepfake Speech Detection in the Wild',authors='Xuechen Liu, Xin Wang, Md Sahidullah, Jose Patino, Héctor Delgado, Tomi Kinnunen, Massimiliano Todisco, Junichi Yamagishi, Nicholas Evans, Andreas Nautsch, and Kong Aik Lee',venue='IEEE/ACM Transactions on Audio, Speech, and Language Processing; author manuscript revised 2023 (first posted 2022)',doi='10.48550/arXiv.2210.02437',url='https://arxiv.org/abs/2210.02437',pdf='https://arxiv.org/pdf/2210.02437'),
 dict(id='P12',year=2024,short='ASVspoof5_Overview',title='ASVspoof 5: Crowdsourced Speech Data, Deepfakes, and Adversarial Attacks at Scale',authors='Xin Wang, Hector Delgado, Hemlata Tak, Jee-weon Jung, Hye-jin Shim, Massimiliano Todisco, Ivan Kukanov, Xuechen Liu, Md Sahidullah, Tomi Kinnunen, Nicholas Evans, Kong Aik Lee, and Junichi Yamagishi',venue='ASVspoof 5 Workshop 2024; open author manuscript',doi='10.48550/arXiv.2408.08739',url='https://arxiv.org/abs/2408.08739',pdf='https://arxiv.org/pdf/2408.08739'),
 dict(id='P13',year=2026,short='XMAD',title='XMAD-Bench: Cross-Domain Multilingual Audio Deepfake Benchmark',authors='Ioan-Paul Ciobanu, Andrei-Iulian Hîji, Nicolae Catalin Ristea, Paul Irofti, Cristian Rusu, and Radu Tudor Ionescu',venue='Findings of the Association for Computational Linguistics: EACL 2026, 3109-3120',doi='10.18653/v1/2026.findings-eacl.162',url='https://aclanthology.org/2026.findings-eacl.162/',pdf='https://aclanthology.org/2026.findings-eacl.162.pdf'),
 dict(id='P14',year=2026,short='ASVspoof5_Results',title='ASVspoof 5: Evaluation of Spoofing, Deepfake, and Adversarial Attack Detection Using Crowdsourced Speech',authors='Xin Wang, Héctor Delgado, Nicholas Evans, Xuechen Liu, Tomi Kinnunen, Hemlata Tak, Kong Aik Lee, Ivan Kukanov, Md Sahidullah, Massimiliano Todisco, and Junichi Yamagishi',venue='IEEE Transactions on Audio, Speech and Language Processing; open author manuscript revised April 2026',doi='10.1109/TASLPRO.2026.3682962',url='https://arxiv.org/abs/2601.03944',pdf='https://arxiv.org/pdf/2601.03944'),
 dict(id='P15',year=2026,short='Meta_LoRA',title='Generalizable speech deepfake detection via meta-learned LoRA',authors='Janne Laakkonen, Ivan Kukanov, and Ville Hautamäki',venue='ICASSP 2026; open author manuscript revised August 2025',doi='10.1109/ICASSP55912.2026.11463170',url='https://arxiv.org/abs/2502.10838',pdf='https://arxiv.org/pdf/2502.10838'),
]

def download(p):
    path=PDF/f"{p['id']}_{p['year']}_{p['short']}.pdf"
    p['file']=str(path.relative_to(OUT))
    try:
        if not path.exists():
            request=urllib.request.Request(p['pdf'],headers={'User-Agent':'Mozilla/5.0 (academic literature download)'})
            with urllib.request.urlopen(request,timeout=55) as response:data=response.read(45_000_001)
            if len(data)>45_000_000 or not data.lstrip().startswith(b'%PDF-'):raise ValueError('Response is not a valid sized PDF')
            temp=path.with_suffix('.part');temp.write_bytes(data)
            reader=PdfReader(temp)
            if not reader.pages:raise ValueError('PDF has no pages')
            temp.replace(path)
        reader=PdfReader(path)
        p.update(status='downloaded',pages=len(reader.pages),bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        text='\n\n'.join(f'PAGE {i+1}\n'+(page.extract_text() or '') for i,page in enumerate(reader.pages))
        (OUT/'evidence').mkdir(exist_ok=True)
        (OUT/'evidence'/f"{p['id']}_fulltext.txt").write_text(text,encoding='utf-8')
    except Exception as exc:p.update(status='link_only',error=str(exc))
    print(p['id'],p['status'],p.get('pages',''),flush=True)
    time.sleep(1)
    return p

if __name__=='__main__':
    (OUT/'papers_catalog.json').write_text(json.dumps(papers,indent=2,ensure_ascii=False),encoding='utf-8')
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(download,papers))
    (OUT/'papers_catalog.json').write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding='utf-8')
    print('Completed',sum(p['status']=='downloaded' for p in results),'of',len(results),flush=True)
