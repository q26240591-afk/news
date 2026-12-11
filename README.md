# 명랑농원 김대리 | 천미해 컨트롤 타워

(주)명랑농원 업무용 웹 대시보드 초안입니다. **아직 GitHub에 올리지 않았습니다.**

## 들어 있는 파일

| 파일 | 역할 |
| --- | --- |
| `index.html` | 화면 뼈대 + 4자리 PIN 잠금 화면 + `noindex` 설정 |
| `styles.css` | 디자인 (라이트/다크, PC 사이드바 / 모바일 상단 탭) |
| `app.js` | 화면 그리기 (data.json을 읽어서 채웁니다) |
| `data.json` | **내용 전부** — 일정·프로젝트·문서·단가. 여기만 바꾸면 화면이 바뀝니다 |
| `data.js` | `data.json`과 같은 내용의 예비 사본 (파일을 직접 열 때 대신 읽힘) |
| `tools/build_data.py` | 단가표(한글 표)와 고구마 CSV에서 `data.json`을 다시 만듦 |
| `tools/sync_events.py` | (주)명랑농원 캘린더에서 업무 일정만 골라 `data.json` 일정을 갱신 |
| `tools/smoke_test.py` | 브라우저 없이 5개 화면이 오류 없이 그려지는지 확인 (`pip install mini-racer` 필요) |
| `robots.txt` | 검색엔진 수집 거부 |

## 화면

- **홈** — KPI 4개(이번 주 일정·다가오는 일정·진행 중 프로젝트·2027 공급가표 품목), 다가오는 일정, 김대리가 챙기는 일, 자동 업데이트 요약
- **캘린더 일정** — (주)명랑농원 캘린더의 업무 일정만. 개인·건강·금전 일정은 넣지 않음
- **드라이브·사업 문서** — 구글 드라이브 자료 4건 + 작업 폴더 산출물 8건
- **상품 단가·마진** — 2027년 공급가표 56행(품목 16종), 2026년 고구마 단가표 30행. 검색·분류 필터
- **자동 업데이트** — 마지막 갱신 시각, 연결 상태, 갱신 방식, PIN 바꾸기

## PIN

- 지금은 **임시 4자리 번호**로 열립니다(번호는 대화에서 안내드렸습니다).
- 화면에서 바로 바꾸기: `자동 업데이트` → `PIN 바꾸기` (그 브라우저에만 저장)
- 모든 기기·배포본에 적용: `data.json`의 `meta.pin.hash`를 새 번호로 바꿔 다시 올립니다.

```bash
python3 work/control-tower/tools/build_data.py --pin 4821
```

`--pin`은 숫자 4자리만 받습니다. 해시로만 저장되기 때문에 파일을 열어도 번호가 그대로 보이지는 않습니다.
(다만 소스를 읽으면 잠금을 우회할 수 있으니, **잠금은 화면 가림용**으로 보고 민감한 자료는 넣지 않습니다.)

## 내용 갱신

```bash
# 1) 캘린더 일정만 새로 (개인 일정은 자동 제외)
python3 work/control-tower/tools/sync_events.py --dry-run   # 먼저 확인
python3 work/control-tower/tools/sync_events.py

# 2) 단가표를 다시 뽑았을 때
python3 work/control-tower/tools/build_data.py

# 3) 화면이 제대로 그려지는지
python3 work/control-tower/tools/smoke_test.py
```

`sync_events.py`는 제목에 업무 키워드가 있는 일정만 넣고, `피부·병원·재판·소송·교회·결혼식·졸업` 같은 단어가 하나라도 있으면 무조건 뺍니다. 뺀 목록은 실행할 때 화면에 찍힙니다.

## 로컬에서 보기

```bash
cd work/control-tower && python3 -m http.server 8000
# 브라우저에서 http://localhost:8000
```

`index.html`을 더블클릭해도 열립니다(이때는 `data.js`를 대신 읽습니다).

## GitHub Pages에 올릴 때 (아직 안 함)

현재 연결된 GitHub 앱 권한은 `contents: write`, `issues: write`, `actions: write`,
`pull_requests: write`, `checks: read`, `statuses: read` 입니다.
**저장소 만들기(administration)와 Pages 켜기(pages) 권한이 없습니다.**

그래서 순서는 이렇게 됩니다.

1. 대표님이 github.com에서 **빈 공개 저장소**를 하나 만듭니다. 이름 예: `control-tower`
   (또는 `q26240591-afk.github.io` — 이 이름이면 주소가 `https://q26240591-afk.github.io/`로 짧아집니다)
2. 이 폴더에서 push (권한 있음)
   ```bash
   cd work/control-tower
   git init -b main
   git add index.html styles.css app.js data.json data.js robots.txt .nojekyll tools README.md
   git commit -m "컨트롤 타워 초안"
   git remote add origin https://github.com/q26240591-afk/control-tower.git
   git push -u origin main
   ```
3. 저장소 **Settings → Pages → Source: Deploy from a branch → `main` / `(root)` → Save**
4. 1~2분 뒤 `https://q26240591-afk.github.io/control-tower/` 로 열립니다.

## 배포 전 체크

- [ ] PIN을 임시 번호에서 대표님이 정한 번호로 바꿨는지
- [ ] `data.json`에 개인 일정·건강·금융·계정 정보가 없는지 (`tools/sync_events.py`가 자동으로 거릅니다)
- [ ] 공개 저장소가 되어도 괜찮은 내용인지 (무료 GitHub Pages는 소스가 공개됩니다)
- [ ] 드라이브 링크는 구글 로그인한 사람만 열립니다 — 링크 자체가 공개되는 점 확인

## 다음에 붙일 것

- 예약 실행(매일 아침)으로 `sync_events.py` → `git commit` → `push` 자동화
- 배포 후에는 이 폴더의 `data.json`만 최신으로 유지하면 화면이 따라옵니다
