""""처음 보는 질문" 2차 세트: 1차에서 검토하지 않은 실제 사용자 질문 (참고용).

선별 기준 (PROTOCOL.md 9.1과 같음)
- 첫 글이 질문이고, 답글이 실제로 답하며, 그 답이 수집한 문서의 특정 조각에 있는 것만 채택한다.
- 질문은 원문 표현을 살려 한두 문장으로 줄인다. 검색할 때 그 스레드의 모든 레코드를 제외한다.
- 챗봇에 넣어 본 결과로 고르지 않는다. (2026-12-01 선별 시점에 실행한 적 없음)

1차와 달라진 점: 후보를 넓혔다. 첫 글에 물음표가 없는 글타래도 검토했고, 문서 저장소의 PR 링크로
답한 글타래도 후보에 넣었다.

실행: python make_unseen2.py  ->  eval/questions/unseen2.jsonl
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECORDS = HERE.parent / "data" / "records" / "records.jsonl"
OUTPUT = HERE / "unseen2.jsonl"
DEV = "doc-devguide-"

# (topic_id, question, gold_evidence)
ACCEPTED = [
    (27292, "I built CPython on macOS and make says the necessary bits to build _gdbm were not found, with no success message. "
            "Did my Python build fail, and how can I fix it?",
     [DEV + "getting-started-setup-building-c08", DEV + "getting-started-setup-building-c26"]),
    (95898, "I want to contribute to the Italian translation of the latest Python documentation. "
            "Is there already someone in charge of it whom I can talk to?",
     [DEV + "documentation-translations-translating-c02"]),
    # 정답 사실(성능 개선 백포트 규칙)이 1차 질문 q009와 겹친다.
    (107625, "I merged a small performance improvement with no public API changes into main. "
             "Is it reasonable to backport it to the maintenance branches?",
     [DEV + "developer-workflow-development-cycle-c03"]),
]

# 기준에 걸쳐 있어 넣지 않기로 한 후보 (2026-12-01, 프로젝트 소유자 확정)
BORDERLINE = {
    19028: "질문이 아니라 제안 형태 (What's New에 넣자). 답글은 문서의 기준을 인용",
    33800: "'다음에 무엇을 해야 하나'처럼 범위가 넓어 정답 조각을 한정하기 어려움",
}

# 검토했지만 뺀 후보와 이유
REJECTED = {
    535: "의견 토론", 2000: "답글이 답을 모른다고 함", 2697: "의견 토론", 2824: "의견 토론, 링크가 곁가지",
    19023: "링크가 곁가지", 21987: "링크한 문서가 질문(구현 설명)에 답하지 않음", 24826: "질문이 아니라 제안",
    31067: "답이 외부 PR 댓글에 있음", 94427: "질문이 아니라 참여 요청",
    68608: "제안 형태이고, 지원 일정 내용이 문서 조각에 없음(별도 표 파일)",
    **{t: "첫 글이 공지·제안·의견 토론이거나 링크가 곁가지" for t in (
        563, 992, 1778, 1975, 11758, 14255, 16090, 17376, 21068, 25238, 26033, 38574, 47282, 49506,
        53335, 71564, 85478, 102284, 106012, 106662, 108369, 109491, 109752)},
}


def main() -> None:
    records, topics = set(), set()
    for line in RECORDS.read_text(encoding="utf-8").splitlines():
        evidence_id = json.loads(line)["evidence_id"]
        records.add(evidence_id)
        if evidence_id.startswith("disc-"):
            topics.add(int(evidence_id.split("-")[1]))
    used = set()
    for name in ("questions.jsonl", "unseen.jsonl"):
        for row in map(json.loads, (HERE / name).read_text(encoding="utf-8").splitlines()):
            used |= {int(g.split("-")[1]) for g in row["gold_evidence"] if g.startswith("disc-")}
            if "exclude_topic" in row:
                used.add(row["exclude_topic"])

    problems, rows = [], []
    for number, (topic_id, question, gold) in enumerate(ACCEPTED, 13):
        if topic_id not in topics:
            problems.append(f"{topic_id}: 스레드가 레코드에 없음")
        if topic_id in used:
            problems.append(f"{topic_id}: 1차 평가셋에서 이미 사용")
        missing = [g for g in gold if g not in records]
        if missing:
            problems.append(f"{topic_id}: 정답 근거 없음 {missing}")
        rows.append({"id": f"u{number:03d}", "question": question, "type": "unseen", "answerable": True,
                     "gold_evidence": gold, "exclude_topic": topic_id})
    if problems:
        raise SystemExit("\n".join(problems))

    with OUTPUT.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"채택 {len(rows)}개, 경계 {len(BORDERLINE)}개, 제외 {len(REJECTED)}개 -> {OUTPUT}")


if __name__ == "__main__":
    main()
