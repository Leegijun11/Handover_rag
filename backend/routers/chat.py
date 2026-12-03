"""챗봇 RAG (담당: 조장) — guidelines 3-3, 3-9, 4-1, 5-9.

핵심 흐름 (LangGraph 그래프, 검색 방식은 core/retrieval.py):
  1. 조회: newcomer_id로 Assignment 조회 -> document_id 확정 (Assignment 없으면 404)
  2. 검색: 그 document_id의 인수인계서와 추가 협업 자료에서 벡터 검색 -> LLM 재정렬
     (자료 전체가 작으면 재정렬과 4를 건너뛰고 검색 순위대로 전부 읽는다)
  3. 생성: 상위 자료와 앞뒤 레코드를 읽고, 답변이 가능한지까지 LLM이 판단해서 생성
  4. 다시 찾기: 읽은 자료에 빠진 것이 있으면 단어 검색을 더해 다시 답변
  5. 인용: 답을 뒷받침하는 자료만 출처로 고른다 (답이 없으면 answered=False + 고정 문구
     — "문서 보강" 언급 절대 금지, guidelines 1-7, 4-1)
  6. 저장: ChatLog 생성 (question_type 분류 포함)

"판단"이 거리(distance) 임계값이 아니라 LLM 판단인 이유: ChromaDB 기본 거리 지표가
코사인이 아니라 L2라 절대값 스케일을 맞추기 까다롭고, 실측해보니 정답 청크의 거리가
무관한 질문의 거리보다 더 크게 나오는 경우도 있어 숫자 하나로 자르는 게 신뢰할 수
없었다(실제 재현: "CS 응대 기준" 질문 — 정답 청크 distance=1.46, "연차 신청" 같은
무관한 질문 distance=1.42로 더 가까움). 검색된 텍스트를 실제로 읽고 판단하는 LLM
쪽이 훨씬 안정적이라 그쪽으로 옮김 — 대신 매 질문마다 LLM 호출이 확정으로 발생함
(이전엔 거리 게이트에서 걸러지면 호출 자체를 스킵했음, 5-9 비용에 참고).
"""

import uuid
from datetime import datetime, timezone
from typing import Literal, TypedDict

from fastapi import APIRouter, Depends, HTTPException, Request
from langgraph.graph import END, StateGraph
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core import retrieval
from core.auth import CurrentUser, get_current_user, require_self
from core.chroma_client import get_collection
from core.database import get_db
from core.llm import chat_complete
from core.rate_limit import IP_RATE_LIMIT, USER_RATE_LIMIT, ip_limiter, user_limiter
from models.chat import ChatLogORM
from models.assignment import get_assignment_by_newcomer
from schemas.chat import ChatLog

router = APIRouter(tags=["chat"])

NO_ANSWER_MESSAGE = "문서에 없는 내용이니 담당자에게 문의하세요."
# LLM에게 "발췌에 답이 없다"는 걸 신호하게 하는 sentinel. 이 문자열이 그대로(다른 말
# 없이) 나오면 answered=False로 처리 — system prompt에서 정확히 이 값만 출력하도록 지시.
NOT_FOUND_SENTINEL = retrieval.NOT_FOUND_SENTINEL


class AskRequest(BaseModel):
    newcomer_id: str
    # 프론트(ChatPage.jsx MAX_QUESTION_LENGTH)는 500자로 막지만, API를 직접 호출하면
    # 그 제한을 우회할 수 있어서 서버 쪽에도 같은 값을 걸어둔다 — 임베딩+LLM 호출 비용이
    # 질문 길이에 비례하므로 이것도 5-9번 비용 방어 항목 중 하나다.
    question: str = Field(min_length=1, max_length=500)


def _get_assignment_document_id(db: Session, newcomer_id: str) -> str | None:
    row = get_assignment_by_newcomer(db, newcomer_id)
    return row.document_id if row else None


class ChatState(TypedDict):
    newcomer_id: str
    question: str
    document_id: str
    records: dict  # record_id -> retrieval.Record
    ranked: list[str]
    context: list[str]  # 답변에 읽힌 record_id
    answered: bool
    answer: str
    sources: list[dict]
    matched_chapter_id: str | None
    question_type: Literal["fact", "procedure", "judgment", "advanced"]


def _classify_question_type(question: str) -> Literal["fact", "procedure", "judgment", "advanced"]:
    result = chat_complete(
        system_prompt=(
            "질문을 fact/procedure/judgment/advanced 중 하나로만 분류해라. "
            "다른 말은 절대 하지 말고 그 단어 하나만 출력해라."
        ),
        user_prompt=question,
        max_tokens=10,
    )
    normalized = result.strip().lower()
    if normalized in ("fact", "procedure", "judgment", "advanced"):
        return normalized  # type: ignore[return-value]
    return "fact"


def _node_search(state: ChatState) -> ChatState:
    collection = get_collection(state["document_id"])
    # 임베딩 모델은 core/llm.py의 EMBEDDING_MODEL 고정값 — 팀원 A의 저장 파이프라인도
    # 반드시 같은 모델을 써야 검색이 맞음 (core/llm.py 상단 설명, guidelines 4-2 참고).
    records = retrieval.load_records(collection)
    candidates = retrieval.vector_candidates(state["question"], collection, records)
    state["records"] = records
    state["ranked"] = (
        candidates if retrieval.fits_all(records) else retrieval.rerank(state["question"], records, candidates)
    )
    return state


def generate_answer(question: str, context: str) -> tuple[bool, str]:
    """발췌(context)만 근거로 질문 하나에 답한다. (answered, answer) 반환.

    seed_demo.py도 데모 챗로그의 답변 텍스트를 실제 챗봇과 똑같이 만들기 위해
    이 함수를 그대로 재사용한다 — 프롬프트가 한 곳(core/retrieval.py)에서만 관리되어야
    두 군데가 따로 놀지 않는다.
    """
    raw_answer = retrieval.write_answer(question, context)
    if NOT_FOUND_SENTINEL in raw_answer:
        return False, NO_ANSWER_MESSAGE
    return True, raw_answer


def _answer_from(state: ChatState) -> None:
    if retrieval.fits_all(state["records"]):
        # 검색 순위대로 둬야 인용한 첫 자료(업무 신호에 남는 챕터)가 가장 관련 있는 자료가 된다.
        context = state["ranked"]
    else:
        context = retrieval.with_neighbors(state["records"], state["ranked"][: retrieval.TOP_K])
    state["context"] = context
    if not context:  # 검색할 자료가 없으면 LLM을 부르지 않고 모른다고 답한다
        state["answered"], state["answer"] = False, NO_ANSWER_MESSAGE
        return
    text = "\n\n".join(state["records"][i].text for i in context)
    state["answered"], state["answer"] = generate_answer(state["question"], text)


def _node_generate(state: ChatState) -> ChatState:
    _answer_from(state)
    return state


def _node_search_again(state: ChatState) -> ChatState:
    """읽은 자료에 빠진 것이 있으면 단어 검색을 더해 다시 답한다."""
    records = state["records"]
    if len(state["context"]) >= len(records):
        return state  # 이미 전부 읽었으면 더 찾을 것이 없다
    query = retrieval.missing_query(state["question"], records, state["context"])
    if query:
        state["ranked"] = retrieval.second_search(state["question"], records, state["ranked"], query)
        _answer_from(state)
    return state


def _source_of(record: retrieval.Record) -> dict:
    return {"type": record.source, "title": record.file, "chapter_id": record.chapter_id, "text": record.text}


def _node_cite(state: ChatState) -> ChatState:
    cited: list[str] = []
    if state["answered"]:
        cited = retrieval.cite(state["question"], state["answer"], state["records"], state["context"])
    records = [state["records"][i] for i in cited]
    state["sources"] = [_source_of(r) for r in records]
    # 리포트의 업무별 신호는 인수인계서 챕터 기준이라, 인용한 첫 인수인계서 챕터를 남긴다.
    # 추가 자료만 근거인 답은 None이다.
    state["matched_chapter_id"] = next((r.chapter_id for r in records if r.chapter_id), None)
    # TODO(연동 필요 — 팀원 A): 4-1 요구사항은 "실패 시 챕터 제목 목록 중 LLM이
    # 근접 추정"을 요구하지만, 챕터 제목 목록을 얻으려면 DocumentChapter 조회가
    # 필요함. 지금은 "추정도 어려우면 None" 폴백으로 처리.
    state["question_type"] = _classify_question_type(state["question"])
    return state


def _make_save_node(db: Session):
    def _node_save(state: ChatState) -> ChatState:
        db.add(
            ChatLogORM(
                log_id=str(uuid.uuid4()),
                newcomer_id=state["newcomer_id"],
                document_id=state["document_id"],
                question=state["question"],
                answer=state["answer"],
                answered=state["answered"],
                matched_chapter_id=state["matched_chapter_id"],
                question_type=state["question_type"],
                created_at=datetime.now(timezone.utc),
            )
        )
        db.commit()
        return state

    return _node_save


def _build_graph(db: Session):
    graph = StateGraph(ChatState)
    graph.add_node("search", _node_search)
    graph.add_node("generate", _node_generate)
    graph.add_node("search_again", _node_search_again)
    graph.add_node("cite", _node_cite)
    graph.add_node("save", _make_save_node(db))
    graph.set_entry_point("search")
    graph.add_edge("search", "generate")
    graph.add_edge("generate", "search_again")
    graph.add_edge("search_again", "cite")
    graph.add_edge("cite", "save")
    graph.add_edge("save", END)
    return graph.compile()


@router.post("/chat/ask")
@user_limiter.limit(USER_RATE_LIMIT)
@ip_limiter.limit(IP_RATE_LIMIT)
def ask(
    request: Request,
    payload: AskRequest,
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_self(current_user, payload.newcomer_id)

    # "조회" 단계 — Assignment 확인은 그래프 진입 전에 수행 (없으면 검색/생성/저장을
    # 아예 안 타야 하므로 그래프 노드가 아니라 사전 체크로 둠, guidelines 3-3).
    document_id = _get_assignment_document_id(db, payload.newcomer_id)
    if document_id is None:
        raise HTTPException(status_code=404, detail="배정된 문서가 없습니다")

    graph = _build_graph(db)
    result = graph.invoke(
        {
            "newcomer_id": payload.newcomer_id,
            "question": payload.question,
            "document_id": document_id,
            "records": {},
            "ranked": [],
            "context": [],
            "answered": False,
            "answer": "",
            "sources": [],
            "matched_chapter_id": None,
            "question_type": "fact",
        }
    )

    return {
        "answer": result["answer"],
        "source_chapter_id": result["matched_chapter_id"],
        "answered": result["answered"],
        "sources": result["sources"],
    }


@router.get("/chat/logs")
def get_logs(
    newcomer_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # 본인(신입) 또는 실제 담당 mentor만 조회 가능 (guidelines 3-9 조회 권한 원칙).
    # mentor 쪽은 이전엔 role만 확인해서, newcomer_id만 알면 남의 신입 로그도
    # 조회할 수 있었다 (TODO로 표시돼 있었으나 미해결 — 실제로 재현 가능한 취약점).
    if current_user["role"] == "newcomer":
        require_self(current_user, newcomer_id)
    else:
        assignment = get_assignment_by_newcomer(db, newcomer_id)
        if assignment is None:
            raise HTTPException(status_code=404, detail="배정된 적 없는 신입입니다")
        if assignment.mentor_id != current_user["user_id"]:
            raise HTTPException(status_code=403, detail="본인이 담당하는 신입이 아닙니다")

    rows = (
        db.query(ChatLogORM)
        .filter_by(newcomer_id=newcomer_id)
        .order_by(ChatLogORM.created_at.desc())
        .all()
    )
    return [
        ChatLog(
            log_id=row.log_id,
            newcomer_id=row.newcomer_id,
            document_id=row.document_id,
            question=row.question,
            answer=row.answer,
            answered=row.answered,
            matched_chapter_id=row.matched_chapter_id,
            question_type=row.question_type,
            created_at=row.created_at,
        )
        for row in rows
    ]
