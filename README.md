# Bioinfo Courses

생물정보 데이터 분석 강의를 한곳에 모아 보여 주는 웹사이트입니다.
[Quarto](https://quarto.org/)로 만들고 GitHub Pages로 배포합니다.

- 사이트: https://heesohee.github.io/bioinfo-courses/
- 지금 올라간 강의: [Python-classes](https://github.com/heesohee/Python-classes) (01, 02), [scRNA-analysis](https://github.com/heesohee/scRNA-analysis) (01~04), [DNA-analysis](https://github.com/heesohee/DNA-analysis) (01), [RNA-analysis](https://github.com/heesohee/RNA-analysis) (01), [Protein-analysis](https://github.com/heesohee/Protein-analysis) (01)
- scRNA-seq 강의 바로가기: https://heesohee.github.io/bioinfo-courses/scrna/

## 구조

강의 내용(노트북, Quarto 페이지, 데이터)은 **각 강의 저장소에 그대로** 두고, 이 저장소는 그것을 가져와 예쁘게 보여 주는 역할만 합니다.

```
bioinfo-courses/
├── courses.yml              어떤 강의를 어떤 순서로 보여 줄지 (여기만 고치면 됨)
├── scripts/build_courses.py 강의 저장소에서 노트북·데이터를 가져와 페이지로 만드는 스크립트
├── _quarto.yml              사이트 설정 (메뉴, 테마)
├── index.qmd                홈 화면
├── python/index.qmd         Python 강의 소개 페이지
├── styles/                  색, 글꼴, 카드 모양
└── .github/workflows/       push하면 자동으로 사이트를 만들어 배포
```

`build_courses.py`가 만드는 `python/01-basics/` 같은 폴더와 `_sidebar.yml`은 git에 올리지 않습니다.

## 내 컴퓨터에서 보기

준비물: Python 3, [Quarto](https://quarto.org/docs/get-started/)

```bash
pip install -r requirements.txt
python scripts/build_courses.py --local ..   # 옆 폴더의 ../Python-classes 사용
quarto preview                               # 브라우저가 열리고, 고치면 바로 반영됨
```

`--local` 없이 실행하면 GitHub에서 강의 저장소를 받아 옵니다 (공개 저장소여야 함).

## 강의 추가하기

1. 강의 저장소를 공개로 만듭니다.
2. `courses.yml`에 강의 덩어리를 추가합니다. (Python 예시를 복사해서 고치면 됩니다.)
3. `_quarto.yml`의 `navbar`에 메뉴를 추가하고, `<강의>/index.qmd` 소개 페이지를 씁니다.
4. `.gitignore`에 `/<강의>/*/`를 추가합니다.
5. `index.qmd` 홈 화면 카드의 `준비 중`을 `공개 중`으로 바꿉니다.

### R로 계산하는 강의 (예: RNA-analysis)

GitHub Actions에는 Python만 설치되어 있어서 R 코드는 이 사이트에서 다시 계산하지 않습니다.
강의 저장소에서 `execute: freeze: auto`로 렌더링해 계산 결과(`_freeze/`)를 함께 올려 두고,
`courses.yml`의 강의에 `freeze: _freeze`를 적으면 그 결과를 그대로 가져다 씁니다.
강의 저장소의 페이지를 고쳤다면 그 저장소에서 다시 렌더링해 `_freeze/`를 갱신한 뒤 push해야 사이트에 반영됩니다.
저장된 결과는 사이트 전체를 만들 때(`quarto render`)만 쓰이고, 파일 하나만 렌더링하면 R로 다시 계산하려고 합니다.

## 배포 (GitHub Pages)

`main`에 push하면 GitHub Actions가 사이트를 만들어 배포합니다.
처음 한 번만 저장소 **Settings → Pages → Source**를 **GitHub Actions**로 바꿔 주세요.

강의 저장소만 바뀌었을 때는 Actions 탭의 **사이트 배포 → Run workflow**를 누르면 최신 내용으로 다시 만듭니다.
