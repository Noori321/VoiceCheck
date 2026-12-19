"""Copy the current course-report cover without rewriting the article package."""
from copy import deepcopy
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tmp/doc_deps'))
from lxml import etree as ET

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS = {'w': W}
OUT = ROOT / 'output/final_20261210'


def main():
    target = OUT / 'VoiceCheck_Research_Manuscript.docx'
    with zipfile.ZipFile(OUT / 'VoiceCheck_Final_Course_Report.docx') as source:
        course = ET.fromstring(source.read('word/document.xml'))
    with zipfile.ZipFile(target) as archive:
        parts = {item.filename: archive.read(item) for item in archive.infolist()}
        entries = archive.infolist()
    original = parts['word/document.xml']
    paper = ET.fromstring(original)
    body = paper.find('w:body', NS)
    if 'Afghan International Islamic University' in ''.join(body[0].itertext()):
        raise SystemExit('A cover is already present; refusing to duplicate it.')
    cover = []
    for node in course.find('w:body', NS):
        assert node.tag != f'{{{W}}}sectPr', 'No cover page break found'
        copied = deepcopy(node)
        assert not copied.xpath('.//*[@r:id or @r:embed or @r:link]', namespaces={
            'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'})
        for text in copied.xpath('.//w:t', namespaces=NS):
            if text.text == 'Deep Learning Project Final Report':
                text.text = 'Deep Learning Research Paper'
        cover.append(copied)
        if node.xpath('.//w:br[@w:type="page"]', namespaces=NS):
            break
    for index, node in enumerate(cover):
        body.insert(index, node)
    section = body.find('w:sectPr', NS)
    title_page = ET.Element(f'{{{W}}}titlePg')
    grid = section.find('w:docGrid', NS)
    section.insert(list(section).index(grid) if grid is not None else len(section), title_page)
    # The source and target share margins and Normal style; retain article layout.
    parts['word/document.xml'] = ET.tostring(paper, xml_declaration=True, encoding='UTF-8', standalone=True)
    backup = ROOT / 'tmp/VoiceCheck_Research_Manuscript_before_cover.docx'
    if not backup.exists():
        backup.write_bytes(target.read_bytes())
    pending = target.with_suffix('.pending.docx')
    with zipfile.ZipFile(pending, 'w') as archive:
        for entry in entries:
            archive.writestr(entry, parts[entry.filename])
    pending.replace(target)
    with zipfile.ZipFile(backup) as before, zipfile.ZipFile(target) as after:
        assert all(before.read(name) == after.read(name) for name in before.namelist()
                   if name != 'word/document.xml')
        old_body = ET.fromstring(before.read('word/document.xml')).find('w:body', NS)
        new_body = ET.fromstring(after.read('word/document.xml')).find('w:body', NS)
        for old, new in zip(list(old_body)[:-1], list(new_body)[len(cover):-1]):
            assert ET.tostring(old) == ET.tostring(new), 'Article content changed'
    print(f'Added {len(cover)} cover elements. Article and all other package parts preserved.')


if __name__ == '__main__':
    main()
