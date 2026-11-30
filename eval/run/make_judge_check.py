"""채점 신뢰도 확인용 시트: 채점된 항목 중 무작위 20개 (PROTOCOL.md 4.1).

사람이 먼저 판정하고, 그다음 파일 맨 아래의 LLM 판정과 비교한다.
실행: python make_judge_check.py  ->  eval/data/review/judge_check.md
"""
import json
import random

import config

OUTPUT = config.EVAL_DIR / "data" / "review" / "judge_check.md"
SAMPLE = 20
SEED = 2026


def main() -> None:
    path = config.RUNS_DIR / "judge_cache.jsonl"
    if not path.exists():
        raise SystemExit("채점 결과가 없습니다. 먼저 score.py를 실행하세요.")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    picked = random.Random(SEED).sample(rows, min(SAMPLE, len(rows)))
    lines = ["# 채점 확인 시트", "",
             "각 항목에서 챗봇 답변이 **질문이 묻는 것을 맞게 답했는지** 참고 답안과 비교해 **먼저 직접 판정**한 뒤, "
             "맨 아래 LLM 판정과 비교하세요.",
             "참고 답안에만 있고 질문이 묻지 않은 세부 사항(작성자, 날짜 등)은 빠져도 됩니다. 틀린 내용을 덧붙였으면 '틀림'입니다.", ""]
    for number, row in enumerate(picked, 1):
        lines += ["---", "", f"## {number}. {row['id']}", "", "```text", row["prompt"], "```", "",
                  "**내 판정**: [ ] 맞음  [ ] 틀림", ""]
    lines += ["---", "", "## LLM 판정 (직접 판정한 뒤에 보세요)", "", "| 번호 | 질문 | LLM 판정 |", "|---|---|---|"]
    lines += [f"| {n} | {r['id']} | {'맞음' if r['correct'] else '틀림'} |" for n, r in enumerate(picked, 1)]
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(picked)}개 -> {OUTPUT}")


if __name__ == "__main__":
    main()
