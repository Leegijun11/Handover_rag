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
}
PROTECTED_SPLITS = {"final", "unseen"}  # --allow-final 없이는 실행하지 않는다

EMBEDDING_MODEL = "text-embedding-3-small"
ANSWER_MODEL = "gpt-4o-mini"
JUDGE_MODEL = "gpt-6-luna"
JUDGE_REASONING_EFFORT = "low"
ANSWER_MAX_TOKENS = 500
ANSWER_TEMPERATURE = 0

BASELINE_TOP_K = 3
DIAGNOSTIC_TOP_K = 50
SENTINEL = "NOT_FOUND_IN_DOCUMENT"

# B0/C2: backend/routers/chat.py의 프롬프트에서 "인수인계서 발췌"만 "사내 자료 발췌"로 바꾼 것
ANSWER_SYSTEM = (
    "너는 신입사원 온보딩을 돕는 사내 챗봇이다. 아래 사내 자료 발췌 내용만 근거로 "
    "간결하고 정확하게 답변하라. 발췌 내용에 질문에 대한 답이 실제로 없으면, "
    f'다른 말 없이 정확히 "{SENTINEL}" 라고만 답하라. 추측하거나 지어내지 마라.'
)
ANSWER_USER = "[사내 자료 발췌]\n{context}\n\n[질문]\n{question}"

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
    return rows
