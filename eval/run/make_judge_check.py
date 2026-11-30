"""채점 신뢰도 확인용 시트 (PROTOCOL.md 4.1).

- 지금 지시문으로 채점한 항목만 대상으로 한다.
- results/judge_check_log.json에 이미 확인한 답은 뺀다.
- 한 번도 확인하지 않은 질문을 질문당 답 하나씩 뽑는다. 남은 새 질문이 없으면 안 본 답에서 뽑는다.

실행: python make_judge_check.py [--sample 20]
      -> eval/data/review/judge_check_round<N>.md
"""
import argparse
import hashlib
import json
import random

import config
import score

REVIEW_DIR = config.EVAL_DIR / "data" / "review"
LOG_PATH = config.RESULTS_DIR / "judge_check_log.json"
SEED = 2026


def answer_hash(prompt: str) -> str:
    return hashlib.sha256(prompt.split("Chatbot answer:\n", 1)[1].encode()).hexdigest()[:16]


def pick(rows: list[dict], checked: list[dict], sample: int) -> list[dict]:
    seen_answers = {(item["id"], item["answer_sha256"]) for item in checked}
    seen_ids = {item["id"] for item in checked}
    unseen = [r for r in rows if (r["id"], answer_hash(r["prompt"])) not in seen_answers]
    fresh = [r for r in unseen if r["id"] not in seen_ids]
    by_question: dict[str, list[dict]] = {}
    for row in fresh or unseen:
        by_question.setdefault(row["id"], []).append(row)
    rng = random.Random(SEED)
    ids = rng.sample(sorted(by_question), min(sample, len(by_question)))
    return [rng.choice(by_question[i]) for i in ids]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", type=int, default=20)
    args = parser.parse_args()
    cache = score.JudgeCache()
    rows = [row for key, row in cache.items.items() if key == score.judge_key(row["prompt"])]
    if not rows:
        raise SystemExit("지금 지시문으로 채점한 결과가 없습니다. 먼저 score.py를 실행하세요.")
    rounds = json.loads(LOG_PATH.read_text(encoding="utf-8"))["rounds"] if LOG_PATH.exists() else []
    picked = pick(rows, [item for r in rounds for item in r["items"]], args.sample)
    if not picked:
        raise SystemExit("확인하지 않은 답이 없습니다.")
    output = REVIEW_DIR / f"judge_check_round{len(rounds) + 1}.md"
    lines = ["# 채점 확인 시트", "",
             "각 항목에서 챗봇 답변이 **질문이 묻는 것을 맞게 답했는지** 참고 답안과 비교해 **먼저 직접 판정**한 뒤, "
             "맨 아래 LLM 판정과 비교하세요.",
             "묻지 않은 세부 사항은 빠져도 됩니다. 묻는 항목이 빠지거나 틀리면, 또는 틀린 내용을 덧붙였으면 '틀림'입니다.", ""]
    for number, row in enumerate(picked, 1):
        lines += ["---", "", f"## {number}. {row['id']}", "", "```text", row["prompt"], "```", "",
                  "**내 판정**: [ ] 맞음  [ ] 틀림", ""]
    lines += ["---", "", "## LLM 판정 (직접 판정한 뒤에 보세요)", "", "| 번호 | 질문 | LLM 판정 |", "|---|---|---|"]
    lines += [f"| {n} | {r['id']} | {'맞음' if r['correct'] else '틀림'} |" for n, r in enumerate(picked, 1)]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(picked)}개 -> {output}")


if __name__ == "__main__":
    main()
