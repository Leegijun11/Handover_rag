"""PROTOCOL.md 6장의 final 통과 기준으로 B0와 확정 구성을 비교한다 (score.py를 먼저 실행).

  1. 질문별 근거 F1(실행 평균)의 차이를 부트스트랩(1만 회, 시드 2026)한 95% 구간이 0을 포함하지 않는다
  2. 차이의 평균이 0.05 이상
  3. 답변 정확도가 B0보다 낮지 않다
  4. 과잉 거절률이 5%p를 넘게 나빠지지 않고, 올바른 거절이 1문항을 넘게 줄지 않는다

실행: python compare_final.py [--split final] [--base B0] [--candidate H3]
"""
import argparse
import json

import numpy as np

import config
from compare import per_question_f1

SAMPLES = 10_000
SEED = 2026


def bootstrap_interval(differences: list[float]) -> tuple[float, float]:
    values = np.asarray(differences, dtype=float)
    rng = np.random.default_rng(SEED)
    means = values[rng.integers(0, len(values), size=(SAMPLES, len(values)))].mean(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return float(low), float(high)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", default="final")
    parser.add_argument("--base", default="B0")
    parser.add_argument("--candidate", default="H3")
    args = parser.parse_args()
    config.select_corpus(config.corpus_of(args.split))
    report = json.loads((config.RESULTS_DIR / f"{args.split}_report.json").read_text(encoding="utf-8"))
    questions = {q["id"]: q for q in config.load_questions(args.split)}
    base, new = report["configs"][args.base], report["configs"][args.candidate]
    before, after = per_question_f1(base, questions), per_question_f1(new, questions)
    differences = [after[i] - before[i] for i in sorted(before)]
    mean_difference = sum(differences) / len(differences)
    low, high = bootstrap_interval(differences)
    b, n = base["overall"], new["overall"]

    checks = {
        "1. 95% 구간이 0을 포함하지 않음 (개선 방향)": low > 0,
        "2. 근거 F1 차이 평균 0.05 이상": mean_difference >= 0.05,
    }
    if b["accuracy"] and n["accuracy"]:
        checks["3. 정확도가 낮아지지 않음"] = n["accuracy"]["mean"] >= b["accuracy"]["mean"] - 1e-9
    refusal_ok = True
    if b["over_refusal"] and n["over_refusal"]:
        refusal_ok &= (n["over_refusal"]["mean"] - b["over_refusal"]["mean"]) * 100 <= 5 + 1e-9
    lost = 0.0
    if b["correct_refusal"] and n["correct_refusal"]:
        unanswerable = sum(not q["answerable"] for q in questions.values())
        lost = (b["correct_refusal"]["mean"] - n["correct_refusal"]["mean"]) * unanswerable
        refusal_ok &= lost <= 1 + 1e-9
    checks["4. 거절 악화가 제한 안"] = refusal_ok

    print(f"{args.base} -> {args.candidate} ({args.split}, {len(differences)}문항)")
    for key in ("evidence_f1", "accuracy", "correct_refusal", "over_refusal"):
        if b[key] and n[key]:
            print(f"  {key:<16}{b[key]['mean'] * 100:6.1f} -> {n[key]['mean'] * 100:6.1f}")
    print(f"  근거 F1 차이 평균 {mean_difference:+.3f}, 95% 구간 [{low:+.3f}, {high:+.3f}]")
    print(f"  좋아진 문항 {sum(d > 1e-9 for d in differences)}, 나빠진 문항 {sum(d < -1e-9 for d in differences)}, "
          f"올바른 거절 감소 {lost:.2f}문항")
    for name, passed in checks.items():
        print(f"  [{'통과' if passed else '미달'}] {name}")
    print("  => 개선 확인" if all(checks.values()) else "  => 개선을 확인하지 못함")

    # 보조 판정 (PROTOCOL_v2.md 6장): 정확도 차이의 95% 구간이 0을 포함하지 않고 평균이 0.05 이상이며 채점 일치율 90% 이상
    if b["accuracy"] and n["accuracy"]:
        from compare_v2 import per_question_accuracy

        acc_before, acc_after = per_question_accuracy(base), per_question_accuracy(new)
        acc_differences = [acc_after[i] - acc_before[i] for i in sorted(acc_before)]
        acc_mean = sum(acc_differences) / len(acc_differences)
        acc_low, acc_high = bootstrap_interval(acc_differences)
        print(f"  [보조] 정확도 차이 평균 {acc_mean:+.3f}, 95% 구간 [{acc_low:+.3f}, {acc_high:+.3f}] "
              f"(구간이 0을 포함하지 않음: {acc_low > 0}, 평균 0.05 이상: {acc_mean >= 0.05}, 채점 일치율 90% 이상은 사람 확인 필요)")


if __name__ == "__main__":
    main()
