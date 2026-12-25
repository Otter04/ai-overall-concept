"""본문 Markdown(AI교재_본문)을 MkDocs용 docs/로 변환한다.
- 숨은 HTML 주석을 뺀다.
- 그림 블록은 제목 + (이미지가 있으면 이미지, 없으면 텍스트 그림)만 남기고 디자인 명세는 뺀다.
- '이해 확인' 상자는 접이식이 아닌 질문 상자로 바꾼다.
사용: python3 build_docs.py <본문 폴더> <출력 docs 폴더>
"""
import re, sys, os, shutil, glob
SRC, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)

def convert_figure(block):
    m = re.search(r'^> \*\*\[그림 (\d+)-(\d+)\]\s*(.*?)\*\*', block, re.M)
    num, title = (f"{m.group(1)}-{m.group(2)}", m.group(3).strip()) if m else ("", "")
    imgs = re.findall(r'^!\[[^\]]*\]\([^)]*\)\s*$', block, re.M)
    code = re.search(r'^```text\n.*?^```', block, re.M | re.S)
    alt = re.search(r'\*\*대체 텍스트:\*\*\s*(.*)$', block, re.M)
    out = ['<figure class="fig" markdown="1">', '']
    if imgs:
        for im in imgs:
            src = re.search(r'\(([^)]*)\)', im).group(1)
            path = os.path.join(SRC, src)
            if src.endswith('.svg') and os.path.exists(path):
                # SVG는 페이지 안에 직접 넣어 사이트 글꼴과 밝은/어두운 화면 색을 따르게 한다
                svg = open(path, encoding='utf-8').read()
                svg = re.sub(r'<svg ([^>]*?)width="\d+" height="\d+"', r'<svg \1', svg, count=1)
                # 페이지에 넣을 때는 그림에 필요 없는 메타데이터 블록을 뺀다(파일 자체는 그대로 둔다)
                svg = re.sub(r'<metadata>.*?</metadata>', '', svg, flags=re.S)
                svg = re.sub(r'\s+xmlns:c2pa="[^"]*"', '', svg)
                # 그림 안의 <style>은 페이지 전체에 적용되므로, 규칙마다 앞에 .fig-svg를 붙여 그림 안으로 한정한다
                svg = re.sub(r'<style>(.*?)</style>', lambda m: '<style>' + re.sub(
                    r'([^{}]+)\{', lambda r: ','.join('.fig-svg ' + x.strip() for x in r.group(1).split(',')) + '{',
                    m.group(1)) + '</style>', svg, flags=re.S)
                out.append('<div class="fig-svg">' + ' '.join(svg.split('\n')) + '</div>')
            else:
                out.append(im if not alt else im.replace('![]', f'![{alt.group(1).strip()}]', 1))
    elif code:
        out.append(code.group(0))
    out += ['', f'<figcaption>그림 {num} {title}</figcaption>', '', '</figure>']
    return '\n' + '\n'.join(out) + '\n'

def convert_check(m):
    lines = [l[2:] if l.startswith('> ') else l[1:] for l in m.group(0).rstrip('\n').split('\n')[1:]]
    return '!!! question "이해 확인"\n\n' + '\n'.join('    ' + l for l in lines) + '\n'

def convert_answer(m):
    lines = [l[2:] if l.startswith('> ') else l[1:] for l in m.group(0).rstrip('\n').split('\n')[1:]]
    return '??? note "답 보기"\n\n' + '\n'.join('    ' + l for l in lines) + '\n'

def sec_link(cell):
    # '2.3', '5장 도입, 5.1' 같은 절 번호를 해당 장 페이지의 절 링크로 바꾼다
    def one(tok):
        tok = tok.strip()
        m = re.fullmatch(r'(\d+)\.(\d+(?:\.\d+)*)', tok)
        if m:
            return f'[{tok}](ch{int(m.group(1)):02d}.md#s{tok.replace(".", "-")})'
        m = re.fullmatch(r'(\d+)장 도입', tok)
        if m:
            return f'[{tok}](ch{int(m.group(1)):02d}.md)'
        return tok
    return ', '.join(one(t) for t in cell.split(','))

def link_glossary(text):
    # 부록 A 표(용어 | 처음 설명한 절 | 뜻)의 둘째 칸만 바꾼다
    out, on = [], False
    for line in text.split('\n'):
        if line.startswith('| 용어 | 처음 설명한 절 |'):
            on = True
        elif on and line.startswith('| ') and not line.startswith('|---'):
            cells = line.split(' | ')
            cells[1] = sec_link(cells[1])
            line = ' | '.join(cells)
        elif not line.startswith('|'):
            on = False
        out.append(line)
    return '\n'.join(out)

def convert(text):
    # 그림 블록 먼저(주석 표시를 쓰므로)
    text = re.sub(r'<!-- 그림 시작[^>]*-->\n(.*?)<!-- 그림 끝[^>]*-->', lambda m: convert_figure(m.group(1)), text, flags=re.S)
    text = re.sub(r'<!--.*?-->\n?', '', text, flags=re.S)
    text = re.sub(r'^> \*\*이해 확인\*\*\n(?:>.*\n?)+', convert_check, text, flags=re.M)
    text = re.sub(r'^> \*\*답\*\*\n(?:>.*\n?)+', convert_answer, text, flags=re.M)
    text = link_glossary(text)
    # 번호가 있는 절 제목에 고정 id(s2-3 같은)를 붙여 다른 쪽에서 링크할 수 있게 한다
    text = re.sub(r'^(#{2,4}) (\d+(?:\.\d+)+) (.*)$', lambda m: f'{m.group(1)} {m.group(2)} {m.group(3)} {{#s{m.group(2).replace(".", "-")}}}', text, flags=re.M)
    # 출처 번호 바로 뒤 괄호([1](작성일 …))가 링크로 읽히지 않게 한다
    text = re.sub(r'(?<![!\\])\[(\d+)\]\((?!https?:)', r'\\[\1\\](', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip() + '\n'

nav = []
for f in sorted(glob.glob(os.path.join(SRC, '[01][0-9]_*.md'))):
    base = os.path.basename(f)
    n = base[:2]
    s = convert(open(f, encoding='utf-8').read())
    open(os.path.join(OUT, f'ch{n}.md'), 'w', encoding='utf-8').write(s)
    nav.append((n, s.split('\n', 1)[0].lstrip('# ').strip()))
img = os.path.join(SRC, 'images')
if os.path.isdir(img):
    shutil.copytree(img, os.path.join(OUT, 'images'), dirs_exist_ok=True)
for n, t in nav:
    print(n, t)
