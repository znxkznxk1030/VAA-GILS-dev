"""Build the two reviewer response letters (one per reviewer) in the format of the lab's template.

Usage: python docs/response_letter/build_response_letters.py <template.docx> <out_dir>

The template (Detailed Response to Reviewers_v20250507.docx) is copied and only its body is replaced, so its
styles, list definitions, page setup and footer are kept. Text comes from the review-tracking sheet
(columns E: comment, L: revised location, M: reply draft) with these edits:
  - internal item IDs (R1-11 ...) are replaced by comment numbers or "다른 심사위원의 의견";
  - terms follow the revised manuscript (제거 실험, 전이 학습 DQN, ...);
  - page numbers are left out (the sheet's pages follow the LaTeX PDF, not the submitted Word file).
An item marked pending=True (reply drafted before the manuscript change) is highlighted as a draft; none is pending now.

Output: docs/response_letter/Detailed Response to Reviewers_심사위원{1,2}.docx are the built letters (copies of the
files sent with the revision). Author fields are blanked and Word is set to remove personal information on save.
"""
import re
import shutil
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from letter_content import AUTHOR_REVISIONS, AUTHOR_REVISION_REPLY, GENERAL, MS_REF_NO, REVIEWERS, TITLE

TEMPLATE, OUT_DIR = Path(sys.argv[1]), Path(sys.argv[2])

TNR = '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>'
BLUE = '0070C0'


def rpr(bold=False, color=None, italic=False, highlight=False, sub=False, underline=False):
    # schema order: rFonts, b, bCs, i, iCs, color, sz, szCs, highlight, u, vertAlign
    x = TNR + ('<w:b/><w:bCs/>' if bold else '') + ('<w:i/><w:iCs/>' if italic else '')
    x += f'<w:color w:val="{color}"/>' if color else ''
    x += '<w:szCs w:val="22"/>'
    x += '<w:highlight w:val="yellow"/>' if highlight else ''
    x += '<w:u w:val="single"/>' if underline else ''
    x += '<w:vertAlign w:val="subscript"/>' if sub else ''
    return f'<w:rPr>{x}</w:rPr>'


def run(text, **kw):
    return f'<w:r>{rpr(**kw)}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>' if text else ''


MATH_UPRIGHT = set('0123456789 =+-−×·,.()[]{}<>≤≥≠∈∪∖/|:;')


def runs(text, **kw):
    """Plain text with $...$ math: letters italic, _{..} subscript, digits and operators upright."""
    out = []
    for k, part in enumerate(re.split(r'\$([^$]*)\$', text)):
        if k % 2 == 0:
            out.append(run(part, **kw))
            continue
        for m in re.finditer(r'_\{([^}]*)\}|(.)', part):
            if m.group(1) is not None:
                out.append(run(m.group(1), italic=True, sub=True, **kw))
            else:
                ch = m.group(2)
                out.append(run(ch, italic=ch not in MATH_UPRIGHT and not ch.isspace(), **kw))
    return ''.join(out)


def para(ppr, body):
    return f'<w:p>{ppr}{body}</w:p>'


def ppr(extra='', style=None, num=None, after0=True, jc=True, run_rpr=''):
    x = f'<w:pStyle w:val="{style}"/>' if style else ''
    x += f'<w:numPr><w:ilvl w:val="0"/><w:numId w:val="{num}"/></w:numPr>' if num else ''
    x += '<w:wordWrap/>' + ('<w:spacing w:after="0"/>' if after0 else '') + extra + ('<w:jc w:val="both"/>' if jc else '')
    return f'<w:pPr>{x}{run_rpr}</w:pPr>'


def blank(color=None):
    return para(ppr(), '')


def header(label, value, highlight=False):
    return para(ppr(after0=False, jc=False), run(label, bold=True) + run(value, highlight=highlight))


def heading(text):
    return para('<w:pPr><w:pStyle w:val="Heading1"/><w:wordWrap/><w:jc w:val="both"/></w:pPr>',
                run(text, bold=True, underline=True))


def label(text, color=None):
    return para(ppr(), run(text, bold=True, color=color))


def text_para(text, color=None, highlight=False, prefix=None):
    body = (run(prefix, bold=True, color=color, highlight=highlight) if prefix else '') + runs(text, color=color, highlight=highlight)
    return para(ppr(), body)


def bullet1(text, highlight=False):
    return para(ppr(style='ListParagraph', num=21), runs(text, color=BLUE, highlight=highlight))


def bullet2(text, highlight=False):
    return para(ppr(style='ListParagraph', num=12), runs(text, color=BLUE, bold=True, highlight=highlight))


def split_locations(loc):
    """'초록, 4.3·4.4절, 5.1절, Table 4, 7장 (1, 18–21, 26쪽)' -> ['초록', '4.3·4.4절', ...] without page numbers."""
    loc = re.sub(r'\s*\((?:[\d–\-, ]+)쪽\)', '', loc)
    parts, depth, cur = [], 0, ''
    for ch in loc:
        depth += ch == '('
        depth -= ch == ')'
        if ch == ',' and depth == 0:
            parts.append(cur.strip())
            cur = ''
        else:
            cur += ch
    parts.append(cur.strip())
    return [p for p in parts if p]


def letter(rev_no):
    items = REVIEWERS[rev_no]
    body = [para(ppr(after0=False, jc=False), run('Detailed Response to Reviewers', bold=True)),
            header('Ms. Ref. No.: ', MS_REF_NO),
            header('Title: ', TITLE),
            blank(),
            heading(f'Response to Reviewer #{rev_no}'),
            label('General Response:', BLUE)]
    for p in GENERAL[rev_no]:
        text, pending = (p, False) if isinstance(p, str) else p
        body.append(text_para(text, BLUE, highlight=pending, prefix='[원고 반영 전 초안] ' if pending else None))
    body.append(blank())
    for n, it in enumerate(items, 1):
        body.append(label(f'Comment #{n}:'))
        where = it.get('where')
        body.append(text_para(it['comment'], prefix=f'[투고본 {where}] ' if where else None))
        body.append(blank())
        body.append(label('Reply:', BLUE))
        pending = it.get('pending', False)
        for k, p in enumerate(it['reply']):
            body.append(text_para(p, BLUE, highlight=pending,
                                  prefix='[원고 반영 전 초안: 수정 후 확정] ' if pending and k == 0 else None))
        body.append(blank())
        body.append(bullet1('수정 위치 (수정본)', highlight=pending))
        for loc in split_locations(it['loc']):
            body.append(bullet2(loc, highlight=pending))
        body.append(blank())
    body.append(heading('Additional Revisions by the Authors (저자 자체 수정 사항)'))
    body.append(text_para('심사의견에서 지적되지는 않았으나 수정 과정에서 함께 고친 사항은 다음과 같습니다.', BLUE))
    body.append(blank())
    for a_id, a_title, a_paras, a_loc in AUTHOR_REVISIONS:
        body.append(bullet1(f'{a_id}. {a_title}'))
        for para_text in a_paras:
            body.append(text_para(para_text, BLUE))
        for loc in split_locations(a_loc):
            body.append(bullet2(loc))
        body.append(blank())
    if AUTHOR_REVISION_REPLY:
        body.append(text_para(AUTHOR_REVISION_REPLY, BLUE))
    return ''.join(body)


def anonymize(work):
    """Blank the template's author fields and make Word strip personal information on every save.

    The template carries its authors' names in docProps/core.xml; the journal asks for anonymous files.
    """
    core = work / 'docProps' / 'core.xml'
    x = core.read_text(encoding='utf-8')
    for tag in ('dc:creator', 'cp:lastModifiedBy'):
        x = re.sub(f'<{tag}>[^<]*</{tag}>', f'<{tag}></{tag}>', x)
    x = re.sub(r'<cp:revision>\d+</cp:revision>', '<cp:revision>1</cp:revision>', x)
    core.write_text(x, encoding='utf-8')
    settings = work / 'word' / 'settings.xml'
    x = settings.read_text(encoding='utf-8')
    if '<w:removePersonalInformation' not in x:
        anchors = list(re.finditer(r'<w:(?:writeProtection|view|zoom)\b[^>]*/>', x))   # schema order
        m = anchors[-1] if anchors else re.search(r'<w:settings\b[^>]*>', x)
        x = x[:m.end()] + '<w:removePersonalInformation/>' + x[m.end():]
    settings.write_text(x, encoding='utf-8')


def build(rev_no, out):
    work = OUT_DIR / f'_build_{rev_no}'
    if work.exists():
        shutil.rmtree(work)
    with zipfile.ZipFile(TEMPLATE) as z:
        z.extractall(work)
    doc = (work / 'word' / 'document.xml').read_text(encoding='utf-8')
    head, rest = doc.split('<w:body>', 1)
    sect = re.search(r'<w:sectPr\b.*?</w:sectPr>', rest, re.S).group(0)
    doc = head + '<w:body>' + letter(rev_no) + sect + '</w:body></w:document>'
    (work / 'word' / 'document.xml').write_text(doc, encoding='utf-8')
    anonymize(work)
    if out.exists():
        out.unlink()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(work.rglob('*')):
            if f.is_file():
                z.write(f, f.relative_to(work).as_posix())
    shutil.rmtree(work)
    print('saved', out)


OUT_DIR.mkdir(parents=True, exist_ok=True)
for r in (1, 2):
    build(r, OUT_DIR / f'Detailed Response to Reviewers_심사위원{r}.docx')
