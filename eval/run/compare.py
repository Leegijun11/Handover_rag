"""두 구성을 PROTOCOL.md 6장의 dev 채택 조건으로 비교한다 (score.py를 먼저 실행).

실행: python compare.py B0 H1 [--split dev]
"""
import argparse
import json

import config
import score


def per_question_f1(entry: dict, questions: dict) -> dict[str, float]:
    return {
        i: score.mean(score.evidence_f1(run["cited"], questions[i]["gold_evidence"]) for run in runs)
        for i, runs in entry["per_question"].items()
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("candidate")
    parser.add_argument("--split", default="dev")
    args = parser.parse_args()
    report = json.loads((config.RESULTS_DIR / f"{args.split}_report.json").read_text(encoding="utf-8"))
    questions = {q["id"]: q for q in config.load_questions(args.split)}
    base, new = report["configs"][args.base], report["configs"][args.candidate]
    b, n = base["overall"], new["overall"]

    higher = n["evidence_f1"]["mean"] > b["evidence_f1"]["mean"]
    separate = n["evidence_f1"]["min"] > b["evidence_f1"]["max"]
    refusal_change = (n["over_refusal"]["mean"] - b["over_refusal"]["mean"]) * 100
    adopted = higher and separate and refusal_change <= 10

    print(f"{args.base} -> {args.candidate} ({args.split})")
    for key in ("evidence_f1", "accuracy", "correct_refusal", "over_refusal"):
        if b[key] and n[key]:
            print(f"  {key:<16}{b[key]['mean'] * 100:6.1f} -> {n[key]['mean'] * 100:6.1f}")
    if "retrieval" in base and "retrieval" in new:
        for key in ("hit@3", "hit@10", "hit@50", "recall@3"):
            print(f"  {key:<16}{base['retrieval'][key] * 100:6.1f} -> {new['retrieval'][key] * 100:6.1f}")
    before, after = per_question_f1(base, questions), per_question_f1(new, questions)
    better = [i for i in before if after[i] > before[i] + 1e-9]
    worse = [i for i in before if after[i] < before[i] - 1e-9]
    print(f"  근거 F1이 좋아진 문항 {len(better)}: {better}")
    print(f"  근거 F1이 나빠진 문항 {len(worse)}: {worse}")
    for group in ("single_gold", "multi_gold"):
        x, y = base["groups"][group]["evidence_f1"], new["groups"][group]["evidence_f1"]
        print(f"  [{group}] n={base['groups'][group]['n']} 근거 F1 {x['mean'] * 100:.1f} -> {y['mean'] * 100:.1f}")
    print(f"  채택 조건: 평균 상승 {higher}, 범위 분리 {separate}, 과잉 거절 변화 {refusal_change:+.1f}%p (<= +10)")
    print("  => 채택" if adopted else "  => 채택하지 않음")


if __name__ == "__main__":
    main()
