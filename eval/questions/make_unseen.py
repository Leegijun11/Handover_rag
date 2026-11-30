""""처음 보는 질문" 세트: 실제 사용자가 토론에 올린 질문 (PROTOCOL.md 9.1).

- 질문: 스레드 첫 글의 표현을 살려 한두 문장으로 줄였다.
- 정답 근거: 다른 사용자가 답글에서 가리킨 문서의, 답이 실제로 들어 있는 조각.
- exclude_topic: 검색할 때 이 스레드의 모든 레코드(disc-<id>-*)를 제외해야 한다.
- 개발 중에는 이 세트의 결과를 보지 않는다. 지표는 근거 관련 지표만 보고한다.

실행: python make_unseen.py  ->  eval/questions/unseen.jsonl
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECORDS = HERE.parent / "data" / "records" / "records.jsonl"
OUTPUT = HERE / "unseen.jsonl"
DEV = "doc-devguide-"

# (topic_id, question, gold_evidence)
ACCEPTED = [
    (37682, "My simple CPython pull request has not been reviewed by any core developer for a long time. How can I get it reviewed?",
     [DEV + "getting-started-pull-request-lifecycle-c22"]),
    (26776, "Why do I need to create both a GitHub issue and a pull request for every CPython change, even a very small one?",
     [DEV + "triage-labels-c08"]),
    (20583, "My old fork of the devguide repository still has a master branch instead of a main branch. How do I fix it?",
     [DEV + "getting-started-git-boot-camp-c08"]),
    (18014, "Should core developers be discouraged from committing directly to main or other branches, and always go through pull requests?",
     [DEV + "core-team-committing-c05"]),
    (1549, "What is the scope of the feature freeze at the first beta? Are small enhancements or API changes still merged, or are only large changes blocked?",
     [DEV + "developer-workflow-development-cycle-c08"]),
    (36286, "The secrets module examples create 16-byte tokens although the docs later suggest 32 or more. How many bytes should a token be?",
     ["doc-pep-0506-c06"]),
    (25815, "Why does the ParamSpec documentation example import Callable from collections.abc instead of typing?",
     ["doc-pep-0585-c02", "doc-pep-0585-c03"]),
    (21089, "The io.TextIOWrapper documentation says the default encoding is locale.getencoding(), which ignores UTF-8 mode. Isn't UTF-8 mode supposed to make UTF-8 the default for text IO?",
     ["doc-pep-0686-c03"]),
    (97559, "Some RFC references in the documentation are links and others are plain text. Should every RFC reference be linked?",
     [DEV + "documentation-style-guide-c09"]),
    (44801, "Is it a good idea to use a row of > characters as a reStructuredText heading underline? Which characters should headings use?",
     [DEV + "documentation-markup-c09"]),
    (44319, "In the docs source, what does the leading dot in a reference like :class:`.datetime` mean, and why is date referenced without it?",
     [DEV + "documentation-markup-c26"]),
    (109020, "Running make venv to build the docs with uv 0.5.31 fails with 'Couldn't parse requirement in pylock.toml: no such comparison operator'. Why?",
     ["doc-pep-0751-c01"]),
]

# 검토했지만 뺀 후보와 이유
REJECTED = {
    44621: "링크가 곁가지, 답이 의견", 28644: "링크가 핵심 질문과 다름", 15592: "링크가 곁가지",
    4137: "링크가 곁가지", 8226: "답이 대화 안에 있고 링크한 옛 문서는 조각을 못 정함",
    2376: "답이 문서가 아님", 2533: "옛 이슈 시스템(bpo) 이야기라 현재 문서에 없음", 2304: "링크가 곁가지",
    2256: "범위가 넓어 정답 조각을 한정할 수 없음", 2105: "링크가 곁가지", 36709: "링크가 곁가지",
    41836: "의견 토론", 16500: "링크가 곁가지", 15463: "링크가 곁가지", 8940: "의견 토론",
    107807: "문서 전체를 가리켜 정답 조각을 정할 수 없음", 82553: "답이 대화 안에 있음",
    48196: "긴 토론, 링크가 곁가지", 52745: "문서에서 답을 찾지 못함",
}


def main() -> None:
    records = set()
    topics = set()
    for line in RECORDS.read_text(encoding="utf-8").splitlines():
        evidence_id = json.loads(line)["evidence_id"]
        records.add(evidence_id)
        if evidence_id.startswith("disc-"):
            topics.add(int(evidence_id.split("-")[1]))
    used = set()
    for line in (HERE / "questions.jsonl").read_text(encoding="utf-8").splitlines():
        for gold in json.loads(line)["gold_evidence"]:
            if gold.startswith("disc-"):
                used.add(int(gold.split("-")[1]))

    problems, rows = [], []
    for number, (topic_id, question, gold) in enumerate(ACCEPTED, 1):
        if topic_id not in topics:
            problems.append(f"{topic_id}: 스레드가 레코드에 없음")
        if topic_id in used:
            problems.append(f"{topic_id}: 본 평가셋에서 이미 사용")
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
    print(f"채택 {len(rows)}개 / 검토 {len(rows) + len(REJECTED)}개 -> {OUTPUT}")


if __name__ == "__main__":
    main()
