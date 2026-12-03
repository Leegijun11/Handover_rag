# -*- coding: utf-8 -*-
"""검색 노드와 core/retrieval.py의 코드 부분 테스트 — OpenAI와 ChromaDB는 가짜로 바꾼다.

확인하는 것: 컬렉션의 청크가 레코드로 바뀌는 규칙, 앞뒤 레코드 묶기, 한글 단어 검색,
LLM 호출이 실패했을 때의 기본값. 검색 품질 자체는 eval/에서 잰다.
"""

from core import retrieval
from routers.chat import _node_search


class FakeCollection:
    """get()과 query()만 흉내 낸다."""

    def __init__(self, rows: list[tuple[str, str, dict | None]]):
        self.rows = rows

    def get(self, include=None):
        ids, documents, metadatas = zip(*self.rows) if self.rows else ((), (), ())
        return {"ids": list(ids), "documents": list(documents), "metadatas": list(metadatas)}

    def query(self, **kwargs):
        return {"ids": [[row[0] for row in self.rows][: kwargs["n_results"]]]}


def records_of(rows):
    return retrieval.load_records(FakeCollection(rows))


def test_handover_and_material_chunks_become_records(monkeypatch):
    rows = [
        ("a", "인수인계 청크", {"chapter_id": "ch-1"}),
        ("b", "PR 청크", {"source": "pr", "file": "pr.md", "order": 0}),
    ]
    monkeypatch.setattr("routers.chat.get_collection", lambda document_id: FakeCollection(rows))
    monkeypatch.setattr("core.retrieval.embed_text", lambda question: [0.1])

    result = _node_search({"document_id": "doc-1", "question": "정산은 언제 하나요?"})

    assert result["ranked"] == ["a", "b"]  # 자료가 작아 재정렬 호출 없음
    assert result["records"]["a"].source == "handover"
    assert result["records"]["a"].chapter_id == "ch-1"
    assert result["records"]["b"].source == "pr"
    assert result["records"]["b"].chapter_id is None


def test_empty_collection_yields_nothing(monkeypatch):
    monkeypatch.setattr("routers.chat.get_collection", lambda document_id: FakeCollection([]))

    result = _node_search({"document_id": "doc-1", "question": "아무 질문"})

    assert result["records"] == {}
    assert result["ranked"] == []


def test_large_collection_is_not_read_whole():
    many = [(str(n), "짧은 글", None) for n in range(retrieval.CANDIDATES + 1)]
    long = [("a", "가" * (retrieval.READ_ALL_MAX_CHARS + 1), None)]

    assert retrieval.fits_all(records_of(many[:-1])) is True
    assert retrieval.fits_all(records_of(many)) is False
    assert retrieval.fits_all(records_of(long)) is False


def test_neighbors_stay_inside_the_same_file_in_order():
    rows = [(f"m{n}", f"회의 {n}", {"source": "minutes", "file": "m.md", "order": n}) for n in range(6)]
    rows.append(("x", "다른 파일", {"source": "pr", "file": "pr.md", "order": 0}))

    context = retrieval.with_neighbors(records_of(rows), ["m3"])

    assert context == ["m1", "m2", "m3", "m4", "m5"]


def test_keyword_search_matches_korean_words_with_particles():
    rows = [
        ("a", "배차 마감은 오후 3시입니다.", {"chapter_id": "c1"}),
        ("b", "휴가 신청은 인사팀에 합니다.", {"chapter_id": "c2"}),
    ]

    assert retrieval.keyword_search(records_of(rows), "마감 시간") == ["a"]


def test_rerank_failure_keeps_the_search_order(monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("API 오류")

    monkeypatch.setattr("core.retrieval.json_complete", fail)
    rows = [(str(n), f"자료 {n}", {"chapter_id": "c"}) for n in range(5)]

    assert retrieval.rerank("질문", records_of(rows), ["4", "3", "2", "1"]) == ["4", "3", "2", "1"]
