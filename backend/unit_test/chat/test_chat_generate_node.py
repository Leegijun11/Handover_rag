# -*- coding: utf-8 -*-
"""답변·다시 찾기·인용 노드 테스트 — LLM 호출은 가짜로 바꾼다 (guidelines 5-10).

mock 규칙은 "정의된 곳"이 아니라 "쓰이는 곳"을 패치하는 것: 노드가 부르는 이름은
core.retrieval.write_answer / missing_query / cite 이다.
"""

from core import retrieval
from routers.chat import (
    NO_ANSWER_MESSAGE,
    NOT_FOUND_SENTINEL,
    _node_cite,
    _node_generate,
    _node_search_again,
)


def record(record_id, source="handover", chapter_id=None, file=None, order=0):
    return retrieval.Record(record_id, f"본문 {record_id}", source, chapter_id, file, f"{source}:{record_id}", order)


def state_with(*records):
    return {
        "question": "정산은 언제 하나요?",
        "records": {r.record_id: r for r in records},
        "ranked": [r.record_id for r in records],
    }


def test_marks_unanswered_when_llm_says_not_found(monkeypatch):
    monkeypatch.setattr("core.retrieval.write_answer", lambda q, c: NOT_FOUND_SENTINEL)
    monkeypatch.setattr("routers.chat.chat_complete", lambda **kwargs: "fact")

    state = _node_cite(_node_generate(state_with(record("a", chapter_id="ch-1"))))

    assert state["answered"] is False
    assert state["answer"] == NO_ANSWER_MESSAGE
    assert state["sources"] == []
    assert state["matched_chapter_id"] is None  # 검색된 챕터를 거짓 출처로 남기지 않는다


def test_cited_handover_chapter_is_kept_for_the_report(monkeypatch):
    monkeypatch.setattr("core.retrieval.write_answer", lambda q, c: "매주 월요일입니다.")
    monkeypatch.setattr("core.retrieval.cite", lambda q, a, records, context: ["p", "a"])
    monkeypatch.setattr("routers.chat.chat_complete", lambda **kwargs: "fact")

    state = _node_cite(
        _node_generate(state_with(record("a", chapter_id="ch-1"), record("p", source="pr", file="pr.md")))
    )

    assert [s["type"] for s in state["sources"]] == ["pr", "handover"]
    assert state["matched_chapter_id"] == "ch-1"


def test_search_again_is_skipped_when_everything_was_read(monkeypatch):
    def fail(*args):
        raise AssertionError("부르면 안 된다")

    monkeypatch.setattr("core.retrieval.write_answer", lambda q, c: "답")
    monkeypatch.setattr("core.retrieval.missing_query", fail)

    state = _node_search_again(_node_generate(state_with(record("a"))))

    assert state["answer"] == "답"


def test_small_collection_is_read_whole_in_search_order(monkeypatch):
    monkeypatch.setattr("core.retrieval.write_answer", lambda q, c: "답")

    state = _node_generate(state_with(*(record(i) for i in "dcbae")))

    assert state["context"] == ["d", "c", "b", "a", "e"]


def test_search_again_answers_once_more_with_the_new_record(monkeypatch):
    answers = iter([NOT_FOUND_SENTINEL, "배포는 금요일입니다."])
    monkeypatch.setattr("core.retrieval.write_answer", lambda q, c: next(answers))
    monkeypatch.setattr("core.retrieval.missing_query", lambda q, records, context: "배포 요일")
    monkeypatch.setattr("core.retrieval.second_search", lambda q, records, ranked, query: ["d", "a", "b", "c"])
    monkeypatch.setattr("core.retrieval.READ_ALL_MAX_CHARS", 0)  # 자료가 많은 경우

    state = _node_search_again(_node_generate(state_with(*(record(i) for i in "abcd"))))

    assert state["answered"] is True
    assert state["context"][0] == "d"
