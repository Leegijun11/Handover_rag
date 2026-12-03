# -*- coding: utf-8 -*-
"""추가 자료를 레코드로 자르는 규칙 테스트 (routers/material.py)."""

from routers.material import split_records


def test_paragraphs_are_grouped_up_to_the_limit_and_labelled():
    chunks = split_records("첫 문단\n\n둘째 문단\n\n셋째 문단", "회의록 · m.md", chunk_chars=14)

    assert chunks == ["[회의록 · m.md]\n첫 문단\n\n둘째 문단", "[회의록 · m.md]\n셋째 문단"]


def test_a_long_paragraph_without_breaks_is_still_split():
    chunks = split_records("가" * 35, "대화 · c.txt", chunk_chars=10)

    assert [len(c.split("\n", 1)[1]) for c in chunks] == [10, 10, 10, 5]


def test_blank_file_yields_no_records():
    assert split_records("  \n\n  ", "문서 · e.md") == []
