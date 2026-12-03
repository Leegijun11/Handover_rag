"""채점 신뢰도 확인용 시트 (PROTOCOL.md 4.1).

- 지금 지시문으로 채점한 항목만 대상으로 한다.
- results/judge_check_log.json에 이미 확인한 답은 뺀다.
- 한 번도 확인하지 않은 질문을 질문당 답 하나씩 뽑는다. 남은 새 질문이 없으면 안 본 답에서 뽑는다.

실행: python make_judge_check.py [--sample 20] [--split final --configs B0 H3] [--exclude q102]
      -> eval/data/review/judge_check_round<N>.md      (직접 판정하는 시트)
         eval/data/review/judge_check_round<N>_llm.md  (LLM 판정. 직접 판정한 뒤에 연다)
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


def pick(rows: list[dict], checked: list[dict], sample: int, any_question: bool = False) -> list[dict]:
    seen_answers = {(item["id"], item["answer_sha256"]) for item in checked}
    seen_ids = set() if any_question else {item["id"] for item in checked}
    unseen = [r for r in rows if (r["id"], answer_hash(r["prompt"])) not in seen_answers]
    fresh = [r for r in unseen if r["id"] not in seen_ids]
    by_question: dict[str, list[dict]] = {}
    for row in fresh or unseen:
        by_question.setdefault(row["id"], []).append(row)
    rng = random.Random(SEED)
    ids = rng.sample(sorted(by_question), min(sample, len(by_question)))
    return [rng.choice(by_question[i]) for i in ids]


def rows_of_split(split: str, configs: list[str], cache: score.JudgeCache) -> list[dict]:
    """해당 split의 실행 기록에서 실제로 나온 답의 채점 결과만 고른다 (같은 답은 한 번)."""
    config.select_corpus(config.corpus_of(split))
    records = config.load_records()
    questions = {q["id"]: q for q in config.load_questions(split)}
    picked: dict[str, dict] = {}
    for name in configs:
        for path in sorted((config.RUNS_DIR / split).glob(f"{name}_run*.jsonl")):
            for line in path.read_text(encoding="utf-8").splitlines():
                result = json.loads(line)
                question = questions[result["id"]]
                if not (question["answerable"] and result["answered"]):
                    continue
                key = score.judge_key(score.judge_prompt(question, result["answer"], records))
                if key in cache.items:
                    picked[key] = cache.items[key]
    return list(picked.values())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", type=int, default=20)
    parser.add_argument("--split", choices=list(config.QUESTION_FILES), help="이 split의 답만 뽑는다")
    parser.add_argument("--configs", nargs="+", default=["B0", "H3"], help="--split과 함께 쓴다")
    parser.add_argument("--exclude", nargs="*", default=[], help="뺄 질문 ID (문제 오류 등)")
    parser.add_argument("--any-question", action="store_true",
                        help="전에 확인한 질문도 새 답이면 뽑는다 (답변 모델을 바꾼 뒤의 확인)")
    args = parser.parse_args()
    cache = score.JudgeCache()
    if args.split:
        rows = rows_of_split(args.split, args.configs, cache)
    else:
        rows = [row for key, row in cache.items.items() if key == score.judge_key(row["prompt"])]
    rows = [row for row in rows if row["id"] not in args.exclude]
    if not rows:
        raise SystemExit("지금 지시문으로 채점한 결과가 없습니다. 먼저 score.py를 실행하세요.")
    rounds = json.loads(LOG_PATH.read_text(encoding="utf-8"))["rounds"] if LOG_PATH.exists() else []
    picked = pick(rows, [item for r in rounds for item in r["items"]], args.sample, args.any_question)
    if not picked:
        raise SystemExit("확인하지 않은 답이 없습니다.")
    output = REVIEW_DIR / f"judge_check_round{len(rounds) + 1}.md"
    lines = ["# 채점 확인 시트", "",
             "각 항목에서 챗봇 답변이 **질문이 묻는 것을 맞게 답했는지** 참고 답안과 비교해 **먼저 직접 판정**한 뒤, "
             "LLM 판정 파일은 모든 항목을 판정한 뒤에 여세요.",
             "묻지 않은 세부 사항은 빠져도 됩니다. 묻는 항목이 빠지거나 틀리면, 또는 틀린 내용을 덧붙였으면 '틀림'입니다.",
             "정말 판단하기 어려우면 '애매'에 표시하세요. 애매는 일치율에서 빼고 개수를 따로 적습니다.", ""]
    for number, row in enumerate(picked, 1):
        lines += ["---", "", f"## {number}. {row['id']}", "", "```text", row["prompt"], "```", "",
                  "**내 판정**: [ ] 맞음  [ ] 틀림  [ ] 애매", ""]
    verdicts = ["# LLM 판정 (직접 판정한 뒤에 보세요)", "", "| 번호 | 질문 | LLM 판정 |", "|---|---|---|"]
    verdicts += [f"| {n} | {r['id']} | {'맞음' if r['correct'] else '틀림'} |" for n, r in enumerate(picked, 1)]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    output.with_name(f"{output.stem}_llm.md").write_text("\n".join(verdicts) + "\n", encoding="utf-8")
    print(f"{len(picked)}개 -> {output}")


if __name__ == "__main__":
    main()
