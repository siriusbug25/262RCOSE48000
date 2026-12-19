# PixelClean

**스크린샷 속 시크릿 자동 탐지·마스킹 도구**

스크린샷 속 API 키·토큰·비밀번호·접속 문자열·개인 키를 찾아, 복원할 수 없는 단색 박스로 가립니다. 모든 처리는 내 컴퓨터 안에서 끝나고, 이미지와 글자는 저장하지 않습니다.

![붙여넣은 원본과 PixelClean 결과. 비밀번호·접속 문자열·토큰은 단색 박스로 가리고, 예시값·커밋 해시·이슈 번호는 남긴다](docs/readme_demo.png)

<sub>화면 속 값은 모두 생성기로 만든 가짜입니다.</sub>

- 고려대학교 2026-2 산학캡스톤디자인 (지도교수 이숙윤) · 김용재 · 김한성 · 신채민 · 조수빈
- 2026-2 AI·SW작품 및 논문 경진대회 SW 부문 출품 (2026-12-18)
- 이 저장소: 탐지 규칙 `rules-v3.16` 스냅샷 (2026-12-16). README 작성 2026-12-19

## 배경

LLM을 이용한 바이브 코딩이 늘면서, 오류가 난 터미널이나 설정 파일 화면을 캡처해 AI 도구에 바로 붙여 넣는 일이 잦아졌습니다. 이런 화면에는 API 키나 비밀번호가 함께 찍히기 쉽습니다.

저희는 이런 상황에서 두 가지 위험이 있다고 판단했습니다.

- 개발이 본업이 아닌 사용자가 늘었습니다. 바이브 코딩으로 가게 홈페이지나 예약 시스템을 직접 만드는 자영업자처럼, `.env`의 키가 무엇이고 왜 지켜야 하는지 모른 채 화면을 그대로 공유할 수 있습니다.
- 숙련된 개발자도 여러 작업을 빠르게 오가다 보면, 캡처 한 장에 키가 섞여 들어간 것을 놓치기 쉽습니다.

공유하기 전에 사람이 매번 확인하지 않아도 화면 속 시크릿을 자동으로 찾아 가려 주는 도구가 필요하다고 보고 이 주제를 정했습니다. 실제 유출 사례와 통계도 이 판단을 뒷받침합니다.

- AI 코딩 에이전트가 300개 넘는 조직의 내부 스크린샷 13,000장 이상을 공개 GitHub에 올린 사례가 있습니다(Glow Labs "PixelLeak", 2026-09).
- 2025년 한 해 공개 GitHub 커밋에 새로 노출된 시크릿은 2,865만 건이고, 유출 사고의 약 28%는 Slack·Jira처럼 저장소 밖에서 일어납니다(GitGuardian 2026).

기존 방법은 스크린샷에서 빈틈이 있습니다.

| 방법 | 한계 |
| --- | --- |
| 시크릿 스캐너 (gitleaks 등) | 텍스트 파일만 읽습니다. 이미지 속 글자와 형식 없는 비밀번호는 못 봅니다 |
| 블러·모자이크 | 흔한 글꼴은 원문이 복원됩니다(Hill et al., PoPETs 2016) |
| 손으로 가리기 | 매번 사람이 해야 하고, 줄바꿈된 값의 뒷부분을 놓치기 쉽습니다 |
| 클라우드 비전 API | 가리려는 화면을 먼저 외부 서버로 보내야 합니다 |

## 탐지 방식

**API 키는 형식으로, 형식 없는 비밀번호는 값이 놓인 자리로 찾습니다.**

```
스크린샷 → ① OCR → ② 줄·블록 연결 → ③ 후보 생성 → ④ 판별 → ⑤ 줄바꿈 연결 → ⑥ 단색 박스
```

| 단계 | 하는 일 | 코드 |
| --- | --- | --- |
| 형식 | 공급자별 고정 형식. 공개 규칙 222개(gitleaks, MIT)에 접속 문자열·개인 키 규칙을 더했습니다. `ghp_…`, `AKIA…`, `-----BEGIN … KEY-----` | `detect/rules/` |
| 자리 | 형식이 없는 비밀번호는 주변 구조로 판단합니다. `키=값`, `mysql -p…` 같은 명령 옵션, 라벨 옆·아래 칸, 표의 비밀번호 열, 대화에서 "DB 비번 뭐였죠?" 다음 말풍선 | `detect/rules/structural.py` |
| 판별 | LightGBM 분류기(특징 83개)가 실제 값·예시값·해시를 나눕니다. `<TOKEN>`, `${VAR}`, 커밋 해시, UUID는 가리지 않습니다 | `detect/filter/` |
| OCR 잡음 | OCR이 잘못 읽은 구분자를 되돌려 다시 찾고, 줄바꿈된 값은 글자 좌표로 잇습니다 | `detect/canon.py`, `detect/pipeline.py` |

설계 원칙은 미탐 최소화입니다. 규칙 하나만 걸려도 후보로 올리고, 오탐은 판별기와 검수 화면에서 걸러 냅니다. 애매한 값은 가린 채 **확인 필요**로 표시해 사람이 마지막에 봅니다.

## 평가 결과

개발에 쓰지 않은 새 평가 화면 300장(시크릿 575개)으로, 평가 규칙을 측정 전에 고정하고 한 번만 쟀습니다(2026-12-16). 외부 도구는 모두 기본 설정이고, 텍스트 스캐너에는 같은 OCR 결과를, 이미지 도구에는 같은 화면을 넣었습니다.

| 도구 | 미탐률 | 시크릿 없는 화면에 친 박스 |
| --- | --- | --- |
| **PixelClean** | **12.7%** (95% 구간 10.2–15.7%) | **56** |
| screenscrub | 36.9% | 383 |
| shotscrub | 48.0% | 165 |
| cleanroom-ai | 59.7% | 74 |
| gitleaks (OCR 글자 입력) | 80.0% | 16 |

- 형식 있는 API 키의 미탐률은 **2.5%**(4/158)로 목표 3%를 달성했습니다. 전체로는 목표에 못 미칩니다.
- 시크릿이 있는 화면 204장 중 71.1%에서는 하나도 놓치지 않았습니다(screenscrub 36.8%, 사후 분석).
- 구성요소별 미탐률: 형식 규칙만 47.5% → +엔트로피 35.1% → +자리 후보 17.0% → +판별기 12.7%
- 처리 시간: 일반 화면 1~1.5초, 글자가 빽빽한 4K 화면 약 8초 (노트북 CPU, 2026-12-02 측정)
- cleanroom-ai는 사전 등록 뒤에 추가로 잰 도구입니다. 평가 화면은 이 프로젝트의 탐지 기준으로 만들었고, 흐린 화면과 개인정보는 뺐습니다.

## 한계

- 형식 없는 비밀번호가 가장 약합니다. 채팅 속 비밀번호 18/41, 표 화면 21/38, PIN 5/24를 놓쳤습니다.
- 놓친 사례마다 규칙을 덧대면 그 화면들에서는 미탐이 16.6%에서 0.8%로 줄었지만, 새 화면에서는 16.2%에서 12.7%로만 줄었습니다. 규칙을 계속 덧붙이는 방식으로는 수렴하지 않습니다.
- 알려진 오탐: docker 포트(`-p 3306:3306`), 표의 계정 열, 주소의 `PW` 뒤 우편번호.
- 개인정보(이메일·전화번호)는 이번 범위에서 뺐습니다.
- 다음 단계: 줄 단위 규칙에서 화면 구조(표·대화) 단위 판정과 로컬 문맥 모델로 옮깁니다. 외부 전송은 계속 0으로 둡니다.

## 설치 및 실행

필요한 것: Python 3.10 이상, Node.js(프론트는 Vite 8 기반). GPU와 인터넷 연결은 필요 없습니다(첫 실행 때 OCR 모델만 내려받습니다).

```bash
python -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -e ".[ocr,server,synth,dev]"
pytest -q                              # 710 passed
```

macOS에서는 LightGBM이 OpenMP를 요구합니다: `brew install libomp`

**검수 화면 (백엔드 + 프론트)**

```bash
uvicorn pixelclean.server.app:app --port 8000      # http://localhost:8000/health
cd frontend && npm ci && npm run dev               # http://localhost:5173
```

브라우저에서 스크린샷을 붙여 넣거나(Ctrl+V) 끌어 놓으면 박스가 뜹니다. 박스를 켜고 끈 뒤 내보내면 새 캔버스에 단색 박스를 그린 PNG가 저장됩니다.

**명령줄**

```bash
python -m pixelclean.cli mask shot.png     # shot.masked.png 생성
python -m pixelclean.cli scan shot.png     # 박스 목록(JSON)만 출력
```

**OCR 없이 탐지기만**

```python
from pixelclean.detect.pipeline import detect
detect(["DB_PASSWORD=Kq7!vRz2mP"])
```

## 저장소 구성

```
pixelclean/      파이썬 패키지
  ocr/           RapidOCR(PP-OCRv5 한국어) 어댑터
  blocks/        OCR 줄 → 텍스트 블록, 글자 위치 → 사각형
  detect/        후보 규칙(rules/), 판별기(filter/), 전체 흐름(pipeline.py)
  server/        FastAPI 로컬 서버
  cli.py         mask / scan 명령
  eval/ data/    평가 도구, 합성 데이터 생성기
frontend/        React + Vite 검수 화면
models/          Stage 2 판별기(LightGBM)
tests/           pytest
docs/            모델 카드, 룰북 대응표, API 계약, 보고서
demo/            가짜 값 시연 이미지
```

관련 문서:
- [docs/MODEL_CARD.md](docs/MODEL_CARD.md): 학습 데이터, 정책, 측정 기록
- [docs/RULEBOOK_TRACE.md](docs/RULEBOOK_TRACE.md): 무엇을 가리고 무엇을 남기는지, 규칙과 테스트의 대응
- [docs/contracts.md](docs/contracts.md): 서버 API 계약

## 데이터 및 원칙

- 판별기 학습: MSR 2026 시크릿 벤치마크(Ahmed et al., CC BY 4.0)의 후보 40,593개와 합성 약 21만 개. 평가 데이터는 학습에 쓰지 못하게 코드로 막았습니다(`pixelclean/data/loaders/`의 `check_role`).
- 테스트와 예시의 값은 모두 생성기(`pixelclean/data/synth/fakes.py`)로 만든 가짜입니다.
- 마스킹은 단색 박스만 씁니다. 블러·모자이크는 쓰지 않고, 내보낼 때는 새 캔버스에 다시 그립니다.

## 사용한 오픈소스

RapidOCR (Apache-2.0) · gitleaks 기본 규칙 (MIT, `pixelclean/detect/rules/gitleaks.toml`) · LightGBM (MIT) · FastAPI · React · Vite

## 라이선스

아직 정하지 않았습니다(팀 협의 중). 정해지기 전까지 코드의 재사용·재배포는 저작자에게 문의해 주세요.

## 참고문헌

1. Glow Labs, "How AI agents exposed developer screenshots from leading tech companies" (PixelLeak), 2026-09-29
2. GitGuardian, "The State of Secrets Sprawl 2026", 2026-03-17
3. Krause et al., "Pushed by Accident: … Handling Secret Information in Source Code Repositories", USENIX Security 2023
4. Hill et al., "On the (In)effectiveness of Mosaicing and Blurring as Tools for Document Redaction", PoPETs 2016(4)
5. Ahmed et al., "Secret Leak Detection in Software Issue Reports using LLMs", MSR 2026 (arXiv:2410.23657)
