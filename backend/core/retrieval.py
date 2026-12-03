"""챗봇 검색 파이프라인 (담당: 조장) — eval/에서 확정한 구성을 서비스에 옮긴 것.

  벡터 검색 상위 30개 -> LLM 재정렬 -> 상위 3개 + 앞뒤 레코드 읽기 -> 답변
  -> 읽은 자료에 빠진 것이 있으면 검색어를 단어 검색(BM25)해 다시 답변
  -> 답을 뒷받침하는 자료만 인용

자료 전체가 작으면(fits_all) 재정렬과 두 번째 검색 없이 검색 순위대로 전부 읽는다. 응답 시간 때문이다.

값과 지시문은 eval/run/config.py와 같다. 서비스에 맞추며 다른 점:
  - 위의 "전부 읽기"는 평가에 없던 서비스용 지름길이다.
  - 단어 검색: 평가 자료는 영어였다. 한글은 조사 때문에 낱말이 안 맞아서 두 글자 조각으로 나눈다.
  - 재정렬·확인·인용 호출이 실패해도 답변은 하도록 기본값으로 넘어간다.
"""

import logging
import re
from dataclasses import dataclass

from rank_bm25 import BM25Okapi

from core.llm import answer_complete, embed_text, json_complete

logger = logging.getLogger("uvicorn.error")

NOT_FOUND_SENTINEL = "NOT_FOUND_IN_DOCUMENT"
HANDOVER = "handover"  # 인수인계서 청크 (metadata에 source가 없다)

CANDIDATES = 30
TOP_K = 3
NEIGHBOR_WINDOW = 2
KEEP_FIRST = 10  # 두 번째 검색 때 첫 순위에서 남기는 수
RERANK_MAX_CHARS = 1200
READ_ALL_MAX_CHARS = 10_000  # 전체가 이 글자 수 이하이고 CANDIDATES개 이하면 전부 읽는다

ANSWER_SYSTEM = (
    "너는 신입사원 온보딩을 돕는 사내 챗봇이다. 아래 사내 자료 발췌 내용만 근거로 "
    "간결하고 정확하게 답변하라. 발췌 내용에 질문에 대한 답이 실제로 없으면, "
    f'다른 말 없이 정확히 "{NOT_FOUND_SENTINEL}" 라고만 답하라. 추측하거나 지어내지 마라.'
)
RERANK_SYSTEM = (
    "너는 검색 결과를 평가한다. 번호가 붙은 각 자료가 질문에 답하는 데 얼마나 필요한지 0~10점으로 매겨라. "
    "10점은 답이 직접 들어 있는 자료, 5점은 관련은 있지만 답은 불완전한 자료, 0점은 무관한 자료다. "
    "질문에 있는 날짜, 이름, 번호 같은 조건이 자료의 내용과 다르면 낮은 점수를 줘라. 모든 번호에 점수를 매겨라."
)
CHECK_SYSTEM = (
    "질문과, 지금까지 찾은 번호가 붙은 자료가 주어진다. 먼저 질문을 항목으로 나눠라. 질문이 알려 달라는 것 "
    "각각, 그리고 질문의 대상을 특정하는 조건(언제 무슨 일이 있었는지, 누가 무엇을 했는지 등) 각각이 하나의 "
    "항목이다. 항목의 내용이 자료에 직접 적혀 있을 때만 found=true로 하고, 짐작하거나 네가 아는 지식으로 "
    "채우지 마라. found=false인 항목이 있으면 그 내용이 들어 있을 자료를 찾는 검색어를 query에 써라. 검색어는 "
    "자료에 쓰인 언어로 쓰고, 자료에서 알게 된 이름, 번호, 제목을 넣어라. 모든 항목이 true면 query는 빈 문자열이다."
)
CITE_SYSTEM = (
    "질문, 답변, 번호가 붙은 자료가 주어진다. 답변의 내용을 직접 뒷받침하는 자료의 번호만 골라라. "
    "답변을 확인하는 데 필요 없는 자료는 고르지 마라."
)


def _object(**properties) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


SCORE_SCHEMA = _object(scores={"type": "array", "items": _object(n={"type": "integer"}, score={"type": "integer"})})
CHECK_SCHEMA = _object(
    items={"type": "array", "items": _object(item={"type": "string"}, found={"type": "boolean"})},
    query={"type": "string"},
)
CITE_SCHEMA = _object(used={"type": "array", "items": {"type": "integer"}})


@dataclass
class Record:
    record_id: str
    text: str
    source: str  # handover | pr | chat | minutes | doc
    chapter_id: str | None
    file: str | None
    group: str  # 앞뒤로 함께 읽는 묶음 (인수인계서는 업무, 추가 자료는 파일)
    order: int


def load_records(collection) -> dict[str, Record]:
    """컬렉션의 모든 청크. order가 없는 예전 청크는 저장된 순서를 쓴다."""
    data = collection.get(include=["documents", "metadatas"])
    records = {}
    for position, (record_id, text, meta) in enumerate(zip(data["ids"], data["documents"], data["metadatas"])):
        meta = meta or {}
        source = meta.get("source", HANDOVER)
        group = f"{source}:{meta.get('file') or meta.get('chapter_id') or record_id}"
        records[record_id] = Record(
            record_id, text, source, meta.get("chapter_id"), meta.get("file"), group, meta.get("order", position)
        )
    return records


def fits_all(records: dict[str, Record]) -> bool:
    """고르지 않고 전부 읽어도 될 만큼 작은가. 벡터 검색이 전부를 순위로 돌려주는 개수여야 한다."""
    return len(records) <= CANDIDATES and sum(len(r.text) for r in records.values()) <= READ_ALL_MAX_CHARS


def _listing(records: dict[str, Record], ids: list[str], limit: int | None = None) -> str:
    return "\n\n".join(f"### 자료 {n}\n{records[i].text[:limit]}" for n, i in enumerate(ids, 1))


def vector_candidates(question: str, collection, records: dict[str, Record]) -> list[str]:
    if not records:
        return []
    result = collection.query(query_embeddings=[embed_text(question)], n_results=min(CANDIDATES, len(records)))
    return [i for i in result["ids"][0] if i in records]


def rerank(question: str, records: dict[str, Record], ids: list[str]) -> list[str]:
    if len(ids) <= TOP_K:
        return ids
    try:
        rows = json_complete(
            RERANK_SYSTEM,
            f"[질문]\n{question}\n\n[자료]\n{_listing(records, ids, RERANK_MAX_CHARS)}",
            SCORE_SCHEMA,
            max_tokens=2000,
        )["scores"]
    except Exception:  # noqa: BLE001 - 재정렬이 실패해도 벡터 순위로 답한다
        logger.warning("재정렬 실패, 검색 순위를 그대로 씁니다", exc_info=True)
        return ids
    scores = {ids[row["n"] - 1]: row["score"] for row in rows if 1 <= row["n"] <= len(ids)}
    return sorted(ids, key=lambda i: -scores.get(i, 0))  # 안정 정렬: 동점은 원래 순위


def with_neighbors(records: dict[str, Record], top: list[str]) -> list[str]:
    """상위 레코드 순서대로, 같은 묶음의 앞뒤 레코드를 붙인다 (중복 제외)."""
    groups: dict[str, list[str]] = {}
    for record in sorted(records.values(), key=lambda r: r.order):
        groups.setdefault(record.group, []).append(record.record_id)
    context: list[str] = []
    for record_id in top:
        group = groups[records[record_id].group]
        position = group.index(record_id)
        nearby = group[max(0, position - NEIGHBOR_WINDOW) : position + NEIGHBOR_WINDOW + 1]
        context += [i for i in nearby if i not in context]
    return context


def write_answer(question: str, context: str) -> str:
    return answer_complete(ANSWER_SYSTEM, f"[사내 자료 발췌]\n{context}\n\n[질문]\n{question}")


def missing_query(question: str, records: dict[str, Record], context: list[str]) -> str:
    """읽은 자료에 빠진 항목이 있으면 검색어, 없으면 빈 문자열."""
    try:
        plan = json_complete(
            CHECK_SYSTEM, f"[질문]\n{question}\n\n[자료]\n{_listing(records, context)}", CHECK_SCHEMA, max_tokens=1000
        )
    except Exception:  # noqa: BLE001 - 확인이 실패하면 처음 답을 그대로 쓴다
        logger.warning("빠진 자료 확인 실패", exc_info=True)
        return ""
    return plan["query"].strip() if any(not item["found"] for item in plan["items"]) else ""


def tokenize(text: str) -> list[str]:
    tokens = []
    for run in re.findall(r"[가-힣]+|[^\W가-힣]+", text.lower()):
        if "가" <= run[0] <= "힣" and len(run) > 1:
            tokens += [run[i : i + 2] for i in range(len(run) - 1)]
        else:
            tokens.append(run)
    return tokens


def keyword_search(records: dict[str, Record], query: str, k: int = CANDIDATES) -> list[str]:
    """단어 검색(BM25). 겹치는 낱말이 하나도 없는 레코드는 뺀다."""
    ids = list(records)
    words = set(tokenize(query))
    documents = [tokenize(records[i].text) for i in ids]
    if not words or not any(documents):
        return []
    scores = BM25Okapi(documents).get_scores(tokenize(query))
    ranked = sorted(range(len(ids)), key=lambda p: -scores[p])
    return [ids[p] for p in ranked if words & set(documents[p])][:k]


def second_search(question: str, records: dict[str, Record], ranked: list[str], query: str) -> list[str]:
    """첫 순위 상위에 단어 검색 결과를 더해 다시 재정렬한 순위."""
    kept = ranked[:KEEP_FIRST]
    added = [i for i in keyword_search(records, query) if i not in kept][: CANDIDATES - len(kept)]
    return rerank(question, records, kept + added) if added else ranked


def cite(question: str, answer: str, records: dict[str, Record], context: list[str]) -> list[str]:
    try:
        used = json_complete(
            CITE_SYSTEM,
            f"[질문]\n{question}\n\n[답변]\n{answer}\n\n[자료]\n{_listing(records, context)}",
            CITE_SCHEMA,
            max_tokens=200,
        )["used"]
    except Exception:  # noqa: BLE001 - 고르지 못하면 1위 자료를 출처로 쓴다
        logger.warning("인용 선택 실패", exc_info=True)
        return context[:1]
    return [context[n - 1] for n in sorted(set(used)) if 1 <= n <= len(context)]
