"""courses.yml에 적힌 강의 저장소에서 노트북과 데이터를 가져와 사이트 페이지로 만든다.

사용법
    python scripts/build_courses.py              # GitHub에서 받아 오기 (GitHub Actions에서 쓰는 방법)
    python scripts/build_courses.py --local ..   # 옆 폴더(../Python-classes 등)에 있는 로컬 저장소 쓰기

만들어지는 것 (모두 .gitignore 대상, 손으로 고치지 않음)
    <course>/<lecture>/index.qmd           강의 소개 페이지
    <course>/<lecture>/<lesson>.ipynb      강의 노트북 (맨 위에 제목과 실습 버튼을 붙인 사본)
    <course>/<lecture>/<lesson>.qmd        .py 예제 모음 페이지, 또는 강의 저장소의 .qmd 페이지 사본
    <course>/<lecture>/images/             .qmd 페이지가 쓰는 그림
    _freeze/<course>/<lecture>/            강의 저장소에 저장해 둔 계산 결과 (courses.yml의 freeze)
    <course>/<lecture>/data/, data.zip     실습 데이터
    _sidebar.yml                           사이트 왼쪽 목차
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SRC_CACHE = ROOT / '_src'          # 받아 온 강의 저장소 (밑줄로 시작해서 Quarto가 무시함)
GUIDE_TAG = '<!-- guide -->'       # 강의 저장소 노트북의 '시작하기 전에' 칸 (사이트에서는 버튼 칸으로 대신함)


# ---------------------------------------------------------------- 강의 저장소 가져오기
def fetch_repo(repo: str, branch: str, local_root: Path | None) -> Path:
    name = repo.split('/')[-1]
    if local_root:
        path = (local_root / name).resolve()
        if not path.exists():
            sys.exit(f'로컬 저장소가 없습니다: {path}')
        print(f'  로컬 사용: {path}')
        return path

    path = SRC_CACHE / name
    if path.exists():
        shutil.rmtree(path)
    url = f'https://github.com/{repo}.git'
    print(f'  받아 오는 중: {url} ({branch})')
    subprocess.run(['git', 'clone', '--depth', '1', '--branch', branch, url, str(path)], check=True)
    return path


# ---------------------------------------------------------------- 노트북 손보기
def src_lines(text: str) -> list[str]:
    lines = text.split('\n')
    return [l + '\n' for l in lines[:-1]] + [lines[-1]]


LIST_ITEM = re.compile(r'\s*([*+-]|\d+\.)\s')


def fix_lists(text: str) -> str:
    """Jupyter는 목록 앞에 빈 줄이 없어도 목록으로 보여 주지만 Quarto(pandoc)는 아니라서, 빈 줄을 넣어 준다."""
    out, in_code = [], False
    for line in text.split('\n'):
        if line.lstrip().startswith('```'):
            in_code = not in_code
        prev = out[-1] if out else ''
        if (not in_code and LIST_ITEM.match(line) and prev.strip()
                and not LIST_ITEM.match(prev) and not prev.startswith((' ', '\t', '|'))):
            out.append('')
        out.append(line)
    return '\n'.join(out)


def first_heading(nb: dict) -> tuple[int, str] | None:
    """첫 마크다운 칸이 '# 제목' 한 줄이면 (칸 번호, 제목)을 돌려준다."""
    for i, c in enumerate(nb['cells']):
        if c['cell_type'] != 'markdown':
            continue
        text = ''.join(c['source']).strip()
        if GUIDE_TAG in text:
            continue
        m = re.fullmatch(r'#\s+(.+)', text)
        return (i, m.group(1).strip()) if m else None
    return None


def action_buttons(course: dict, lecture: dict, lesson: dict) -> str:
    repo, branch, src = course['repo'], course['branch'], lecture['src']
    buttons = []
    if lesson.get('practice'):
        colab = f'https://colab.research.google.com/github/{repo}/blob/{branch}/{src}/{lesson["practice"]}'
        buttons.append(f'[<i class="bi bi-rocket-takeoff"></i> Colab에서 실습하기]({colab}){{.btn .btn-primary .btn-sm role="button"}}')
    if lecture.get('data'):
        buttons.append('[<i class="bi bi-download"></i> 실습 데이터 (zip)](data.zip){.btn .btn-outline-primary .btn-sm role="button"}')
    if lesson.get('notebook'):
        gh = f'https://github.com/{repo}/blob/{branch}/{src}/{lesson["notebook"]}'
        label = '노트북 원본 보기' if lesson.get('practice') == lesson['notebook'] else '정답 노트북 보기'
        buttons.append(f'[<i class="bi bi-github"></i> {label}]({gh}){{.btn .btn-outline-secondary .btn-sm role="button"}}')
    return ' '.join(buttons)


def build_notebook(course, lecture, lesson, lecture_src: Path, out_dir: Path):
    nb = json.loads((lecture_src / lesson['notebook']).read_text(encoding='utf-8'))

    # 강의 저장소용 안내 칸은 빼고, 첫 '# 제목' 칸은 페이지 제목으로 옮긴다.
    nb['cells'] = [c for c in nb['cells'] if GUIDE_TAG not in ''.join(c['source'])]
    head = None if lesson.get('keep_heading') else first_heading(nb)
    if head:
        del nb['cells'][head[0]]
        while nb['cells'] and ''.join(nb['cells'][0]['source']).strip() == '****':
            del nb['cells'][0]

    for c in nb['cells']:
        text = ''.join(c['source'])
        if c['cell_type'] == 'code':
            # 정답 노트북은 answer/ 폴더 기준 경로(../data/)를 쓰므로 사이트 위치(./data/)에 맞춘다.
            c['source'] = src_lines(text.replace('../data/', './data/'))
        elif c['cell_type'] == 'markdown':
            c['source'] = src_lines(fix_lists(text))

    front = {'title': lesson['title']}
    if lesson.get('description'):
        front['description'] = lesson['description']
    if lesson.get('practice') == lesson['notebook']:
        how = '아래 노트북을 읽으며 흐름을 익히고, 같은 노트북을 Colab에서 열어 직접 실행해 보세요.'
    else:
        how = '아래는 정답이 채워진 노트북입니다. 읽으면서 흐름을 익히고, 직접 해 볼 때는 빈칸 노트북을 여세요.'
    callout = (
        '::: {.callout-tip appearance="simple" icon=false}\n'
        '## 이 페이지 사용법\n'
        + how + '\n\n'
        + action_buttons(course, lecture, lesson) + '\n:::'
    )
    nb['cells'][:0] = [
        {'cell_type': 'raw', 'metadata': {}, 'source': src_lines('---\n' + yaml.safe_dump(front, allow_unicode=True) + '---')},
        {'cell_type': 'markdown', 'metadata': {}, 'source': src_lines(callout)},
    ]
    nb.setdefault('metadata', {})['kernelspec'] = {'name': 'python3', 'display_name': 'Python 3', 'language': 'python'}
    (out_dir / f'{lesson["slug"]}.ipynb').write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding='utf-8')


# ---------------------------------------------------------------- .py 예제 모음 페이지
def split_header(code: str) -> tuple[str, str]:
    """파일 맨 위의 설명(주석 줄 또는 docstring)과 나머지를 나눈다."""
    m = re.match(r'\s*"""(.*?)"""\s*\n', code, re.S)
    if m:
        return m.group(1).strip(), code[m.end():].lstrip('\n')
    lines = code.split('\n')
    n = 0
    while n < len(lines) and lines[n].startswith('#'):
        n += 1
    header = '\n'.join(l[1:].strip() for l in lines[:n])
    return header, '\n'.join(lines[n:]).lstrip('\n')


def build_scripts_page(course, lecture, lesson, lecture_src: Path, out_dir: Path):
    repo, branch, src = course['repo'], course['branch'], lecture['src']
    parts = [
        '---', yaml.safe_dump({'title': lesson['title'], 'description': lesson.get('description', '')},
                              allow_unicode=True).strip(), '---', '',
        '::: {.callout-tip appearance="simple" icon=false}',
        '## 이 페이지 사용법',
        '아래 파일들은 노트북이 아니라 **터미널에서 실행하는 파이썬 파일**입니다. '
        '저장소를 내려받은 뒤 해당 폴더에서 `python 파일이름.py`로 실행해 보세요.\n',
        f'[<i class="bi bi-github"></i> 파일 폴더 보기](https://github.com/{repo}/tree/{branch}/{src}){{.btn .btn-outline-secondary .btn-sm role="button"}}',
        ':::', '',
    ]
    for rel in lesson['scripts']:
        code = (lecture_src / rel).read_text(encoding='utf-8')
        header, body = split_header(code)
        title, _, rest = header.partition('\n')
        parts += [f'## {rel}', '']
        if title:
            parts += [f'**{title.strip()}**', '']
        for line in rest.strip().split('\n'):
            if line.strip():
                parts += [line.strip() + '  ']
        parts += ['', f'```{{.python filename="{rel}"}}', body.rstrip(), '```', '']
    (out_dir / f'{lesson["slug"]}.qmd').write_text('\n'.join(parts), encoding='utf-8')


# ---------------------------------------------------------------- 강의 저장소의 Quarto 페이지
FRONT_MATTER = re.compile(r'\A---\n(.*?)\n---\n', re.S)
IMAGE_REF = re.compile(r'\]\((images/[^)\s]+)')


def build_page(course, lecture, lesson, lecture_src: Path, out_dir: Path):
    """강의 저장소에 이미 써 둔 .qmd 페이지를 가져온다. 페이지가 쓰는 images/ 그림도 함께 복사한다."""
    text = (lecture_src / lesson['page']).read_text(encoding='utf-8')
    m = FRONT_MATTER.match(text)
    front = yaml.safe_load(m.group(1)) if m else {}
    body = text[m.end():] if m else text
    front['title'] = lesson['title']                      # 목차와 같은 제목 (courses.yml 기준)
    if lesson.get('description'):
        front['description'] = lesson['description']

    for rel in sorted(set(IMAGE_REF.findall(body))):
        dest = out_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(lecture_src / rel, dest)

    parts = ['---', yaml.safe_dump(front, allow_unicode=True, sort_keys=False).strip(), '---', '']
    if lesson.get('code'):
        repo, branch = course['repo'], course['branch']
        links = ' '.join(
            f'[<i class="bi bi-github"></i> {path}](https://github.com/{repo}/tree/{branch}/{path})'
            '{.btn .btn-outline-secondary .btn-sm role="button"}'
            for path in lesson['code'])
        parts += ['::: {.callout-tip appearance="simple" icon=false}', '## 이 페이지의 코드',
                  '페이지에 나온 명령은 저장소 최상위 폴더에서 실행합니다.\n', links, ':::', '']
    header = '\n'.join(parts)
    (out_dir / f'{lesson["slug"]}.qmd').write_text(header + body, encoding='utf-8')
    if lecture.get('freeze'):
        copy_frozen(lecture, lesson, lecture_src, out_dir, header)


def copy_frozen(lecture, lesson, lecture_src: Path, out_dir: Path, header: str):
    """강의 저장소가 저장해 둔 Quarto 계산 결과(_freeze)를 이 사이트의 _freeze로 옮긴다.

    R 코드가 든 페이지도 이 결과가 있으면 다시 계산하지 않으므로, 사이트를 만들 때 R이 필요 없다.
    페이지 위치와 제목이 바뀌므로 저장된 본문의 머리말, 그림 폴더 이름, 라이브러리 경로를 맞춰 준다.
    """
    frozen_root = lecture_src / lecture['freeze']
    stem, slug = Path(lesson['page']).stem, lesson['slug']
    src = frozen_root / stem
    if not src.exists():                     # 계산할 코드가 없는 페이지
        return
    rel = out_dir.relative_to(ROOT)
    dest = ROOT / '_freeze' / rel / slug
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(src, dest)

    up = '../' * len(rel.parts)              # 강의 폴더에서 사이트 최상위 site_libs까지
    for path in dest.glob('execute-results/*.json'):
        data = json.loads(path.read_text(encoding='utf-8'))
        result = data['result']
        md = result['markdown']
        m = FRONT_MATTER.match(md)
        body = (md[m.end():] if m else md).replace(f'{stem}_files/', f'{slug}_files/')
        result['markdown'] = header + body
        result['includes'] = json.loads(re.sub(r'(?<=")site_libs/', up + 'site_libs/',
                                               json.dumps(result.get('includes', {}), ensure_ascii=False)))
        path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')

    libs = frozen_root / 'site_libs'
    if libs.exists():
        shutil.copytree(libs, ROOT / '_freeze' / 'site_libs', dirs_exist_ok=True)


# ---------------------------------------------------------------- 강의 소개 페이지, 목차
def build_lecture_index(course, lecture, lecture_src: Path, out_dir: Path):
    repo, branch, src = course['repo'], course['branch'], lecture['src']
    lines = ['---', yaml.safe_dump({'title': lecture['title'], 'description': lecture.get('description', '')},
                                   allow_unicode=True).strip(), '---', '', '## 이 강의에서 볼 것', '']
    for i, lesson in enumerate(lecture['lessons'], 1):
        lines.append(f'{i}. [{lesson["title"]}]({lesson["slug"]}.{page_ext(lesson)})')
    lines += ['', '## 자료', '']
    if lecture.get('slides'):
        slides = lecture['slides']
        if slides.lower().endswith('.pdf'):
            # PDF는 사이트에 함께 올려 브라우저에서 바로 열리게 한다. (GitHub raw 링크는 누르면 바로 내려받아진다)
            name = Path(slides).name
            shutil.copy2(lecture_src / slides, out_dir / name)
            lines.append(f'- <i class="bi bi-file-earmark-pdf"></i> 강의 슬라이드 (PDF, 새 탭에서 열림): '
                         f'[{name}]({name}){{target="_blank"}}')
        else:
            lines.append(f'- <i class="bi bi-file-earmark-ppt"></i> 강의 슬라이드: '
                         f'[{slides}](https://github.com/{repo}/raw/{branch}/{src}/{slides})')
    if lecture.get('data'):
        lines.append('- <i class="bi bi-download"></i> 실습 데이터: [data.zip](data.zip)')
    if src in ('.', ''):  # 저장소 최상위가 강의 폴더인 경우
        lines.append(f'- <i class="bi bi-github"></i> 원본 저장소: [{repo}](https://github.com/{repo})')
    else:
        lines.append(f'- <i class="bi bi-github"></i> 원본 폴더: [{src}](https://github.com/{repo}/tree/{branch}/{src})')
    (out_dir / 'index.qmd').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def page_ext(lesson: dict) -> str:
    return 'ipynb' if lesson.get('notebook') else 'qmd'


def sidebar_entry(slug: str, course: dict) -> dict:
    contents = [{'text': '강의 소개', 'href': f'{slug}/index.qmd'}]
    for lecture in course['lectures']:
        base = f'{slug}/{lecture["slug"]}'
        contents.append({
            'section': lecture['title'],
            'href': f'{base}/index.qmd',
            'contents': [
                {'text': l['title'], 'href': f'{base}/{l["slug"]}.{page_ext(l)}'}
                for l in lecture['lessons']
            ],
        })
    return {'id': slug, 'title': course['title'], 'style': 'docked', 'contents': contents}


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--local', type=Path, help='강의 저장소들이 들어 있는 로컬 폴더 (예: ..)')
    args = ap.parse_args()

    courses = yaml.safe_load((ROOT / 'courses.yml').read_text(encoding='utf-8'))
    sidebars = []
    for slug, course in courses.items():
        print(f'[{slug}] {course["title"]}')
        repo_dir = fetch_repo(course['repo'], course['branch'], args.local)
        for lecture in course['lectures']:
            lecture_src = repo_dir / lecture['src']
            out_dir = ROOT / slug / lecture['slug']
            if out_dir.exists():
                shutil.rmtree(out_dir)
            out_dir.mkdir(parents=True)

            if lecture.get('data'):
                shutil.copytree(lecture_src / lecture['data'], out_dir / 'data',
                                ignore=shutil.ignore_patterns('.DS_Store'))
                shutil.make_archive(str(out_dir / 'data'), 'zip', out_dir, 'data')

            # 실행하지 않는 강의는 노트북에 저장된 결과를 그대로 보여 준다.
            # freeze가 있는 강의는 저장된 계산 결과만 쓰고 다시 계산하지 않는다.
            execute = {'enabled': True, 'freeze': True} if lecture.get('freeze') \
                else {'enabled': bool(lecture.get('execute'))}
            (out_dir / '_metadata.yml').write_text(yaml.safe_dump({'execute': execute}), encoding='utf-8')

            build_lecture_index(course, lecture, lecture_src, out_dir)
            for lesson in lecture['lessons']:
                if lesson.get('scripts'):
                    build_scripts_page(course, lecture, lesson, lecture_src, out_dir)
                elif lesson.get('page'):
                    build_page(course, lecture, lesson, lecture_src, out_dir)
                else:
                    build_notebook(course, lecture, lesson, lecture_src, out_dir)
            print(f'  {lecture["title"]}: {len(lecture["lessons"])}개 페이지')
        sidebars.append(sidebar_entry(slug, course))

    (ROOT / '_sidebar.yml').write_text(
        '# scripts/build_courses.py가 만든 파일입니다. 직접 고치지 말고 courses.yml을 고치세요.\n'
        + yaml.safe_dump({'website': {'sidebar': sidebars}}, allow_unicode=True, sort_keys=False),
        encoding='utf-8')
    print('완료. 이제  quarto preview  로 확인하세요.')


if __name__ == '__main__':
    main()
