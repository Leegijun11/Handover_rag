"""검수용 시트를 만든다: 무작위로 고른 질문마다 '질문 / 참고 답안 / 정답 근거 원문 / 원본 링크'를 한 곳에 모은다.

출력은 eval/data/review/spot_check.md (원본 텍스트가 들어 있으므로 git에 올라가지 않는 폴더).
실행: python make_review_sheet.py [seed]
"""
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
OUTPUT = DATA / "review" / "spot_check.md"

# 유형별 뽑을 개수 (합계 12)
QUOTA = {"pr_fact": 1, "pr_content": 2, "minutes": 2, "pep_meta": 1, "multi": 2, "discussion": 2, "unanswerable": 2}
MAX_CHARS = 1600


def main() -> None:
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 2026
    records = {}
    for line in (DATA / "records" / "records.jsonl").read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        records[record["evidence_id"]] = record
    questions = [json.loads(l) for l in (HERE / "questions.jsonl").read_text(encoding="utf-8").splitlines()]

    rng = random.Random(seed)
    picked = []
    for kind, count in QUOTA.items():
        pool = [q for q in questions if q["type"] == kind]
        picked += rng.sample(pool, count)

    lines = [f"# 질문 검수 시트 (seed {seed}, {len(picked)}개)\n",
             "각 질문마다 **참고 답안이 원문과 맞는지**, **정답 근거 ID가 답을 담고 있는지** 확인하세요.\n",
             "답 없음 질문은 원문이 없으므로 '검색 팁'에 적은 말로 직접 찾아 보고, 정말 없는지 확인하세요.\n"]
    for number, q in enumerate(picked, 1):
        lines.append(f"\n---\n\n## {number}. {q['id']} · {q['type']} · {'답 있음' if q['answerable'] else '답 없음'}\n")
        lines.append(f"**질문**: {q['question']}\n")
        lines.append(f"**참고 답안(제가 작성)**: {q['reference_answer']}\n")
        if q["answerable"]:
            lines.append(f"**정답 근거 ID**: {', '.join(q['gold_evidence'])}\n")
            for evidence_id in q["gold_evidence"]:
                record = records[evidence_id]
                text = record["text"]
                if len(text) > MAX_CHARS:
                    text = text[:MAX_CHARS] + "\n[...잘림, 전체는 원본 링크에서]"
                lines.append(f"\n### 원문: `{evidence_id}`  \n원본 링크: {record['meta']['url']}\n")
                lines.append("```text\n" + text + "\n```\n")
        else:
            lines.append("**검색 팁**: 질문의 핵심 단어(예: 직책 이름, 날짜, 숫자)를 "
                         "`eval/data/records/records.jsonl`에서 검색(Ctrl+F)해서 답이 정말 없는지 확인하세요.\n")
        lines.append("\n**검수 결과**: [ ] 맞음  [ ] 답안 틀림  [ ] 근거 ID 틀림  [ ] 질문 모호\n")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(picked)}개 질문 -> {OUTPUT}")
    print("뽑힌 질문:", [q["id"] for q in picked])


if __name__ == "__main__":
    main()
