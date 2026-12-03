<div align="center">

<img src="docs/images/hero.png" alt="HANDOVER" width="720">

# HANDOVER

**넘기는 사람도, 받는 사람도 편한 인수인계**

인수인계서와 협업 자료를 근거로 답하는 신입 업무보조 챗봇 + 사수를 위한 업무 적응도 리포트

`FastAPI` · `React` · `MySQL` · `ChromaDB` · `OpenAI` · `LangGraph`

</div>

---

## 1. 무엇을 푸는 서비스인가

인수인계서는 넘겨도, **신입이 실제로 이해했는지는 아무도 모릅니다.**

- 신입은 문서를 받고도 같은 질문을 사수에게 반복하고,
- 사수는 체크리스트의 "읽었음" 표시를 믿을 수밖에 없습니다. 자가 체크라 검증할 방법이 없습니다.

> 시장 조사(`docs/시장조사.md`)에서도 인수인계 비용은 신입이 아니라 **사수 쪽**에서 발생했습니다. 신입 1명당 반복 질문으로 시니어의 시간이 약 2.3주 소모되는 사례가 있고, 그 답은 대부분 이미 문서 어딘가에 있습니다.

HANDOVER는 이 문제를 두 방향에서 풉니다.

| 대상 | 제공하는 것 |
|---|---|
| **신입** | 배정된 인수인계서와 협업 자료를 근거로 답하는 챗봇 + 체크리스트 |
| **사수** | 신입의 질문·체크리스트 기록에서 뽑은 **적응도 리포트** (신입에게는 노출되지 않음) |

사수가 인수인계서를 올리고 신입 1명에게 배정하면, 신입은 그 문서 범위 안에서 챗봇에게 묻고 체크리스트를 체크합니다. 사수는 그 흔적으로 "누가 어디서 막혔는지"를 면담 없이 봅니다.

---

## 2. 화면

<table>
<tr>
<td width="50%"><b>신입 · 챗봇</b><br>답변마다 출처 업무 태그가 붙습니다.<br><img src="docs/images/chat.png"></td>
<td width="50%"><b>신입 · 체크리스트</b><br>업무별로 묶여 진행도가 보입니다.<br><img src="docs/images/newcomer-checklist.png"></td>
</tr>
<tr>
<td><b>사수 · 적응도 리포트 (순조로운 신입)</b><br>종합 점수와 5축 레이더.<br><img src="docs/images/report-a.png"></td>
<td><b>사수 · 적응도 리포트 (주의가 필요한 신입)</b><br>"완료로 체크한 업무를 이후에도 다시 묻고 있습니다."<br><img src="docs/images/report-b.png"></td>
</tr>
<tr>
<td colspan="2"><b>사수 · 체크리스트 관리</b><br>인수인계서에서 AI가 실습 항목 후보를 제안하고, 사수가 골라서 저장합니다.<br><img src="docs/images/mentor-checklist.png" width="50%"></td>
</tr>
</table>

---

## 3. 핵심 기능과 설계

### 3-1. 문서에 없으면 "모른다"고 답하는 RAG 챗봇

```mermaid
flowchart LR
    Q[신입 질문] --> A[배정 조회<br/>Assignment → document_id]
    A --> S[벡터 검색<br/>인수인계서 + 협업 자료]
    S --> R[LLM 재정렬]
    R --> G[상위 자료와 앞뒤 읽고<br/>답이 있는지 판단 + 생성]
    G --> C{빠진 것이 있나}
    C -->|있음| B[단어 검색 BM25로<br/>다시 찾아 답변] --> E
    C -->|없음| E[근거 자료만 인용]
    E --> L[(ChatLog 저장)]
```

- **클라이언트가 보낸 `document_id`를 믿지 않습니다.** `newcomer_id`로 배정을 먼저 조회해 그 신입이 볼 수 있는 문서만 검색합니다. 배정이 없으면 404입니다.
- **"충분히 유사한가"를 거리 임계값이 아니라 LLM 판단으로 처리했습니다.** ChromaDB 기본 거리는 L2라 절대값 기준을 세우기 어렵고, 실측해 보니 정답 청크의 거리(1.46)가 무관한 질문의 거리(1.42)보다 오히려 컸습니다. 숫자 하나로 자르는 방식은 신뢰할 수 없어서, 검색된 텍스트를 실제로 읽는 쪽으로 옮겼습니다.
- **답변 실패 시 "문서를 보강하겠다"는 식의 말을 하지 않습니다.** 그 프레이밍은 사수용 리포트에서만 씁니다.

### 3-2. 협업 자료까지 근거로 답하기

인수인계서만으로는 답할 수 없는 질문이 있습니다. 그래서 사수가 **PR, 대화, 회의록, 문서**(`.txt`/`.md`)를 인수인계서에 덧붙이면 챗봇이 함께 근거로 답하고, 어느 파일을 근거로 했는지 보여줍니다.

**먼저 실험으로 확인한 뒤 넣었습니다.** 공개 협업 자료 20,491건에서 통과 기준을 미리 정했고, 개선할 때 보지 않은 시험에서 근거 F1(인용한 자료가 맞는 정도)이 1차 57.7 → 76.8, 2차 68.4 → 74.7로 통과했습니다. 상세: [eval/README.md](eval/README.md)

**서비스에 넣은 뒤의 확인** (데모 회사 2곳의 인수인계서와 질문 148개, 정식 시험이 아닌 점검):

| | 기존 방식 | 새 방식 |
|---|---|---|
| 문서 관련 질문 140개 중 답함 | 116 | **137** |
| 출처 업무가 질문의 의도와 같음 | 89 | **125** |
| 문서 밖 질문 8개 거절 | 8 | 8 |
| 응답 시간 (중앙값) | **1.9초** | 9.3초 |

### 3-3. 체크리스트 "완료"를 검증하는 적응도 리포트

체크리스트 완료는 신입의 자가 체크라 그 자체로는 믿기 어렵습니다. 그래서 **질문 기록과 교차**합니다. 예를 들어 "배차 절차 읽어보기"를 완료하고도 같은 업무를 19번 더 물었다면 이해가 덜 된 신호입니다.

서버가 4개 신호를 계산하고, LLM은 그 결과를 사수가 바로 행동할 수 있는 문장으로 풀어 씁니다.

| 신호 | 보는 것 |
|---|---|
| `growth_curve` | 질문 유형(사실 확인 → 절차 → 판단 → 심화)이 기간별로 어떻게 이동했는지 |
| `chapter_heatmap` | 업무(챕터)별 질문 횟수 |
| `gap_task` | 완료 체크 후에도 같은 업무를 계속 묻는 항목 |
| `silence_risk` | 질문이 급감한 구간 |

- **계산과 서술을 분리했습니다.** 숫자를 LLM이 만들지 않으므로 지어낼 여지가 없습니다.
- **신호마다 "이 숫자가 무엇인지"를 프롬프트에 함께 넘깁니다.** 데모 리포트에서 LLM이 "업무별 질문 12건"을 "12명이 긍정적으로 반응했다"로 잘못 서술하는 걸 발견해서 고친 부분입니다. 신호 이름만 주면 값을 잘못 해석합니다.
- 화면에서는 `silence_risk`를 점수로 쓰지 않고 **활동 꾸준함**(질문했거나 체크리스트를 완료한 날 ÷ 평일의 60%)으로 대체했습니다. 원래 지표는 "질문이 많을수록 좋다"로 읽혀서, 적응해서 질문이 줄어든 신입이 감점되기 때문입니다.

### 3-4. 체크리스트 초안 생성

인수인계서 챕터를 순회하며 신입이 직접 해볼 실습 항목을 LLM이 제안합니다. **저장은 하지 않고 미리보기만 반환**하고, 사수가 골라서 저장합니다(저장·편집은 별도 모듈). 챗봇·초안 생성·리포트 세 흐름은 모두 LangGraph의 `StateGraph`로 단계를 명시적으로 구성했습니다.

---

## 4. 아키텍처

```mermaid
flowchart TB
    subgraph FE[Frontend — React / Vite]
      N[신입 화면<br/>챗봇 · 체크리스트]
      M[사수 화면<br/>업로드 · 배정 · 체크리스트 · 리포트]
    end
    subgraph BE[Backend — FastAPI]
      R1[chat · checklist_draft · report<br/>LangGraph + OpenAI]
      R2[document · checklist<br/>파싱 · 청킹 · 임베딩]
      R3[user · assignment · auth<br/>JWT · bcrypt]
    end
    DB[(MySQL<br/>정형 데이터)]
    VDB[(ChromaDB<br/>문서별 컬렉션)]
    OAI[OpenAI API]
    FE -->|Bearer JWT| BE
    R1 --> DB
    R1 --> VDB
    R1 --> OAI
    R2 --> DB
    R2 --> VDB
    R2 --> OAI
    R3 --> DB
```

| 영역 | 선택 |
|---|---|
| 백엔드 | FastAPI, SQLAlchemy, Pydantic |
| 정형 DB / 벡터 DB | MySQL / ChromaDB (문서별 컬렉션) |
| LLM | 답변 `gpt-6.1-terra`, 그 밖 `gpt-4o-mini`, 임베딩 `text-embedding-3-small` |
| 단어 검색 | rank-bm25 (한글은 두 글자 조각) |
| 다단계 로직 | LangGraph |
| 인증 | JWT(PyJWT) + bcrypt, 모든 API에서 토큰의 `user_id`/`role`과 요청 값을 서버가 대조 |
| 프론트 | React 18, Vite |
| 배포 | Vercel(프론트) + Railway(백엔드, MySQL, 영구 볼륨) |

---

## 5. 엔지니어링 포인트

세 명이 병렬로 개발했고, 저는 **조장**으로 데이터 모델·API 명세·폴더 구조를 먼저 고정한 뒤 AI 파이프라인(챗봇 RAG, 체크리스트 초안, 리포트)과 테스트를 맡았습니다.

- **보안 버그를 직접 재현해 수정:** 다른 사수가 남의 신입 리포트와 챗로그를 조회할 수 있었습니다. 소유권 검증을 추가하고 통합 테스트로 고정했습니다.
- **테스트:** 단위 61개(OpenAI·ChromaDB mock) + 통합 18개(실제 로컬 MySQL). 검색은 성공했는데 LLM이 "없다"고 답한 경우, 검색된 챕터를 거짓 출처로 보여주지 않는지도 확인합니다.
- **데모 데이터 품질을 수치로 개선:** 데모 질문의 미답변율이 **56.5%**임을 확인했고, 원인이 너무 짧은 인수인계서(챕터당 55~123자)여서 문서를 보강해 **9.5%**로 낮췄습니다.

---

## 6. 한계와 다음 단계

- **응답이 느려졌습니다.** 질문 하나에 LLM을 여러 번 불러 중앙값이 1.9초에서 9.3초가 됐고 비용도 늘었습니다. 줄이는 것이 다음 과제입니다.
- **실험은 영어 공개 자료 기준입니다.** 한국어 문서와 실제 회사 데이터에서 정식 시험을 하지 않았습니다.
- **여러 자료를 이어야 하는 질문과 회의록·목록 질문이 약합니다.**
- **협업 자료는 `.txt`/`.md` 업로드만** 됩니다. GitHub·메신저 자동 연동과 삭제 기능은 없습니다.
- **적응도 리포트는 인수인계서 업무 기준**이라, 협업 자료만 근거인 답은 업무별 신호에 잡히지 않습니다.
- **지난 대화를 다시 열면** 협업 자료 출처는 보이지 않습니다 (저장하지 않음).

---

## 7. 실행 방법

### 사전 준비
Python 3.12, Node 18+, MySQL 8

```bash
# 백엔드
cd backend
python -m venv .venv && source .venv/Scripts/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # OPENAI_API_KEY, MYSQL_*, JWT_SECRET_KEY, DEMO_USER_IDS 등을 채움
uvicorn main:app --reload --port 8000

# 프론트엔드 (다른 터미널)
cd frontend
npm install
npm run dev -- --port 5173
```

### 데모 데이터 시딩
가입 없이 체험할 수 있도록 4개 회사(새싹커머스 · 한빛물류 · 미래테크 · 그린푸드)의 사수 1명 + 신입 3명 데이터를 채웁니다.

```bash
cd backend
python scripts/seed_demo.py                       # 점검 모드: OpenAI 호출 없음, 예상 호출 수만 출력
python scripts/seed_demo.py --execute --only a    # 회사 한 곳만 실제로 넣기
python scripts/seed_demo.py --execute             # 4곳 전부 (OpenAI 과금 발생)
# 배포 서버에 넣을 때: --api https://<백엔드 URL>
```

`http://localhost:5173/demo`에서 회사를 고르면 됩니다. 직접 로그인하려면 `demo-mentor-{a..d}@handover.demo` / `demo-newcomer-{a..d}@handover.demo`, 비밀번호는 `demo-handover-2026`입니다.

### 테스트
```bash
cd backend
pytest unit_test/           # 서버·DB·OpenAI 없이 실행
pytest integration_test/    # 로컬 MySQL 필요
```

---

## 8. 저장소 구조와 문서

```
handover_rag/
├── backend/
│   ├── main.py            # 앱 진입점, 라우터 등록, 공통 에러 핸들러
│   ├── routers/           # chat · checklist_draft · report · document · checklist · user · assignment
│   ├── schemas/  models/  # API 형태(Pydantic) / DB 형태(SQLAlchemy)
│   ├── core/              # database · chroma_client · auth · rate_limit · llm
│   ├── scripts/           # seed_demo.py 등
│   ├── unit_test/  integration_test/
├── frontend/src/          # api · services · pages · components
├── eval/                  # 협업 자료 검색 평가와 개선 (실험 코드, 보고서)
├── guidelines/            # 개발 전에 고정한 스펙 문서 (데이터 모델, API 명세, 프롬프트 브리프 등)
└── docs/                  # 시장 조사, 스크린샷
```

병렬 개발의 충돌을 줄이려고, 코드를 쓰기 전에 `guidelines/`에 **데이터 모델(2), API 명세(3), 담당별 프롬프트 브리프(4), 폴더 구조(5)** 를 먼저 확정했습니다. 필드명과 엔드포인트는 조장만 바꿀 수 있게 했고, 통합 시점의 실측 기록과 결정 사유도 같은 문서에 남겼습니다.

### 팀

| 담당 | 범위 |
|---|---|
| 조장 (이기준) | 챗봇 RAG, 체크리스트 초안 생성, 적응도 리포트, 테스트, 스펙 문서 |
| 팀원 A (재환) | 문서 파싱·청킹·임베딩, 체크리스트 저장·편집, 배포 |
| 팀원 B (종훈) | 사용자·배정·인증, React 프론트엔드 전체, 데모 데이터 |

---
