"""평가 설정. 값은 PROTOCOL.md를 따른다. 측정 후에 바꾸려면 변경 기록을 남긴다."""
import json
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = EVAL_DIR.parent
RECORDS_PATH = EVAL_DIR / "data" / "records" / "records.jsonl"
INDEX_DIR = EVAL_DIR / "data" / "index"
RUNS_DIR = EVAL_DIR / "data" / "runs"
RESULTS_DIR = EVAL_DIR / "results"
QUESTION_FILES = {
    "dev": EVAL_DIR / "questions" / "questions.jsonl",
    "final": EVAL_DIR / "questions" / "questions.jsonl",
    "unseen": EVAL_DIR / "questions" / "unseen.jsonl",
    "company": EVAL_DIR / "data" / "external" / "enterpriserag" / "questions.jsonl",
    "dev2": EVAL_DIR / "questions" / "questions.jsonl",  # 2차 연습 문제: 1차의 dev + final
    "test2": EVAL_DIR / "questions" / "test2.jsonl",
    "real15": EVAL_DIR / "questions" / "unseen.jsonl",  # 실제 질문 15개: unseen.jsonl 12개 + unseen2.jsonl 3개
}
UNSEEN2_PATH = EVAL_DIR / "questions" / "unseen2.jsonl"
CORRECTIONS_PATH = EVAL_DIR / "questions" / "corrections_v2.json"  # dev2에만 적용 (PROTOCOL_v2.md 3장)
PROTECTED_SPLITS = {"final", "unseen", "company", "test2", "real15"}  # --allow-final 없이는 실행하지 않는다

# 자료 묶음(corpus): split "company"만 다른 회사 자료를 쓴다
CORPORA = {
    "python": (RECORDS_PATH, INDEX_DIR),
    "python_j1": (EVAL_DIR / "data" / "records_j1" / "records.jsonl", EVAL_DIR / "data" / "index_j1"),
    "company": (EVAL_DIR / "data" / "external" / "enterpriserag" / "records.jsonl",
                EVAL_DIR / "data" / "external" / "enterpriserag" / "index"),
}


# 구성별로 다른 레코드를 쓰는 경우 (적지 않은 구성은 split의 자료를 쓴다)
CONFIG_CORPUS = {"J1": "python_j1", "J2": "python_j1", "J2b": "python_j1", "J3": "python_j1", "K1": "python_j1", "K2": "python_j1", "K3": "python_j1", "K4": "python_j1"}


def corpus_of(split: str) -> str:
    return "company" if split == "company" else "python"


def select_corpus(name: str) -> None:
    global RECORDS_PATH, INDEX_DIR
    RECORDS_PATH, INDEX_DIR = CORPORA[name]

EMBEDDING_MODEL = "text-embedding-3-small"
ANSWER_MODEL = "gpt-4o-mini"
JUDGE_MODEL = "gpt-6-luna"
JUDGE_REASONING_EFFORT = "low"
ANSWER_MAX_TOKENS = 500
ANSWER_TEMPERATURE = 0
# K1: 답변 모델만 바꾼다. 이 모델은 추론을 켜면 temperature=0을 받지 않아 온도는 기본값이다 (experiments.md)
K1_ANSWER_MODEL = "gpt-6.1-terra"
ANSWER_PARAMS = {
    ANSWER_MODEL: {"temperature": ANSWER_TEMPERATURE, "max_completion_tokens": ANSWER_MAX_TOKENS},
    K1_ANSWER_MODEL: {"reasoning_effort": "low", "max_completion_tokens": 3000},
}
# 답변 모델이 다른 구성 (적지 않은 구성은 ANSWER_MODEL)
CONFIG_ANSWER_MODEL = {"K1": K1_ANSWER_MODEL, "K2": K1_ANSWER_MODEL, "K3": K1_ANSWER_MODEL, "K4": K1_ANSWER_MODEL}

BASELINE_TOP_K = 3
DIAGNOSTIC_TOP_K = 50
# H1: 벡터와 BM25 상위 FUSION_DEPTH개를 RRF(상수 RRF_CONSTANT)로 합친다 (experiments.md)
FUSION_DEPTH = 50
RRF_CONSTANT = 60
# H2: 벡터 상위 RERANK_CANDIDATES개를 ANSWER_MODEL이 0~10점으로 다시 정렬한다
RERANK_CANDIDATES = 30
RERANK_MAX_CHARS = 1200
RERANK_SYSTEM = (
    "너는 검색 결과를 평가한다. 번호가 붙은 각 자료가 질문에 답하는 데 얼마나 필요한지 0~10점으로 매겨라. "
    "10점은 답이 직접 들어 있는 자료, 5점은 관련은 있지만 답은 불완전한 자료, 0점은 무관한 자료다. "
    "질문에 있는 날짜, 이름, 번호 같은 조건이 자료의 내용과 다르면 낮은 점수를 줘라. 모든 번호에 점수를 매겨라."
)
RERANK_USER = "[질문]\n{question}\n\n[자료]\n{candidates}"
# H3: H2의 답을 뒷받침하는 자료를 골라 인용한다
CITE_SYSTEM = (
    "질문, 답변, 번호가 붙은 자료가 주어진다. 답변의 내용을 직접 뒷받침하는 자료의 번호만 골라라. "
    "답변을 확인하는 데 필요 없는 자료는 고르지 마라."
)
CITE_USER = "[질문]\n{question}\n\n[답변]\n{answer}\n\n[자료]\n{sources}"
SENTINEL = "NOT_FOUND_IN_DOCUMENT"
# J2: 상위 자료만으로 답이 모자라면 검색어를 만들어 한 번 더 검색한다 (experiments.md)
NEIGHBOR_WINDOW = 2  # J3: 상위 레코드의 앞뒤에서 함께 읽는 수
SECOND_KEEP_FIRST = 10  # 첫 검색의 재정렬 상위에서 남기는 수. 나머지 자리는 두 번째 검색 결과로 채운다
SECOND_SYSTEM = (
    "질문과, 지금까지 찾은 번호가 붙은 자료가 주어진다. 이 자료만으로 질문이 묻는 것을 모두 답할 수 있으면 "
    "need_more=false, query는 빈 문자열로 답하라. 묻는 것 중 자료에 없는 부분이 있고 자료에 나온 단서로 다른 "
    "자료를 더 찾아야 하면 need_more=true로 하고, 빠진 부분이 들어 있을 자료를 찾는 검색어를 query에 써라. "
    "검색어는 자료에 쓰인 언어로 쓰고, 자료에서 알게 된 이름, 번호, 제목을 넣어라."
)
SECOND_USER = "[질문]\n{question}\n\n[자료]\n{sources}"
# J2b: 항목별로 확인하게 하고, 다시 검색할지는 코드가 정한다
SECOND_ITEMS_SYSTEM = (
    "질문과, 지금까지 찾은 번호가 붙은 자료가 주어진다. 먼저 질문을 항목으로 나눠라. 질문이 알려 달라는 것 "
    "각각, 그리고 질문의 대상을 특정하는 조건(언제 무슨 일이 있었는지, 누가 무엇을 했는지 등) 각각이 하나의 "
    "항목이다. 항목의 내용이 자료에 직접 적혀 있을 때만 found=true로 하고, 짐작하거나 네가 아는 지식으로 "
    "채우지 마라. found=false인 항목이 있으면 그 내용이 들어 있을 자료를 찾는 검색어를 query에 써라. 검색어는 "
    "자료에 쓰인 언어로 쓰고, 자료에서 알게 된 이름, 번호, 제목을 넣어라. 모든 항목이 true면 query는 빈 문자열이다."
)

# K4: K3의 확인 지시문만 바꾼다 (experiments.md)
SECOND_ITEMS_SYSTEM_K4 = (
    "질문과, 지금까지 찾은 번호가 붙은 자료가 주어진다. 답하는 데 빠진 자료가 있는지 확인하라.\n"
    "1. 항목은 두 가지뿐이다: 질문이 알려 달라는 것, 그리고 질문이 대상을 특정하려고 적은 조건. 질문에 적히지 "
    "않은 항목은 만들지 마라.\n"
    "2. 조건 항목은 그 조건이 말하는 사건이나 말이 자료에 직접 적혀 있을 때만 found=true다. 같은 대상을 다룬 다른 "
    "문서가 있다는 것만으로는 안 된다.\n"
    "3. 질문이 해당하는 것을 여러 개 모두 묻는데 자료에 있는 것이 전부인지 알 수 없으면 found=false다.\n"
    "4. 짐작하거나 네가 아는 지식으로 채우지 마라.\n"
    "found=false인 항목이 있으면 query에 검색어를 써라. 검색어는 낱말이 그대로 일치해야 찾는 검색에 쓰인다. 질문 "
    "문장을 옮겨 쓰지 말고, 빠진 자료에 실제로 적혀 있을 낱말(자료에서 알게 된 이름, 번호, 제목, 날짜)을 자료의 "
    "언어로 써라. 모든 항목이 true면 query는 빈 문자열이다."
)

# B0/C2: backend/routers/chat.py의 프롬프트에서 "인수인계서 발췌"만 "사내 자료 발췌"로 바꾼 것
ANSWER_SYSTEM = (
    "너는 신입사원 온보딩을 돕는 사내 챗봇이다. 아래 사내 자료 발췌 내용만 근거로 "
    "간결하고 정확하게 답변하라. 발췌 내용에 질문에 대한 답이 실제로 없으면, "
    f'다른 말 없이 정확히 "{SENTINEL}" 라고만 답하라. 추측하거나 지어내지 마라.'
)
ANSWER_USER = "[사내 자료 발췌]\n{context}\n\n[질문]\n{question}"
# K2: 거절 문장은 그대로 두고 답하는 방식 세 줄을 더한다 (experiments.md)
ANSWER_SYSTEM_K2 = ANSWER_SYSTEM + (
    "\n답할 때는 질문이 묻는 항목을 먼저 파악해 각 항목에 빠짐없이 답하라. 이유나 대상이 여러 개면 자료에 있는 것을 "
    "모두 적어라.\n질문이 묻지 않은 내용은 덧붙이지 마라.\n자료에 적힌 사실을 바꿔 해석하지 마라."
)
# 답변 지시문이 다른 구성 (적지 않은 구성은 ANSWER_SYSTEM)
CONFIG_ANSWER_SYSTEM = {"K2": ANSWER_SYSTEM_K2}

# C1: 자료 없이 모델의 지식만으로 답하는 대조군
CLOSED_BOOK_SYSTEM = (
    "너는 신입사원 온보딩을 돕는 사내 챗봇이다. 네가 알고 있는 지식으로 간결하고 정확하게 답변하라. "
    f'확실히 알지 못하면 다른 말 없이 정확히 "{SENTINEL}" 라고만 답하라. 추측하거나 지어내지 마라.'
)

# v2 (2026-12-01): 사람 판정과의 일치율이 v1에서 70%였다. 기준은 프로젝트 소유자가 승인 (PROTOCOL.md 4.1)
JUDGE_SYSTEM = (
    "You grade a chatbot answer. The reference answer is the source of truth.\n"
    "Set correct=true if the chatbot answer correctly answers what the question asks. "
    "Details that appear in the reference answer but are not asked by the question may be omitted.\n"
    "Set correct=false if any item the question asks for is missing or wrong, "
    "or if the answer adds a statement that contradicts the reference answer.\n"
    "Ignore language (Korean or English), wording and style.\n"
    "If reference items are listed, the answer must identify all of them and must not add wrong ones.\n"
    "An answer that is vague about an asked item, or only restates the question, is incorrect."
)


def load_groups() -> list[list[str]]:
    """같은 대화·문서에 속한 레코드 ID 묶음 (collect/build_groups.py가 만든다)."""
    return json.loads(RECORDS_PATH.with_name("groups.json").read_text(encoding="utf-8"))


def load_records() -> dict[str, dict]:
    records = {}
    for line in RECORDS_PATH.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        records[record["evidence_id"]] = record
    return records


def load_questions(split: str) -> list[dict]:
    rows = [json.loads(line) for line in QUESTION_FILES[split].read_text(encoding="utf-8").splitlines()]
    if split in ("dev", "final"):
        rows = [row for row in rows if row["split"] == split]
    if split == "real15":
        rows += [json.loads(line) for line in UNSEEN2_PATH.read_text(encoding="utf-8").splitlines()]
    if split == "dev2":
        fixes = json.loads(CORRECTIONS_PATH.read_text(encoding="utf-8"))
        rows = [{**row, **fixes.get(row["id"], {}).get("changes", {})} for row in rows]
    return rows
