"""두 구성을 PROTOCOL_v2.md 6장의 dev2 채택 조건으로 비교한다 (score.py를 먼저 실행).

  J2, J3, K3: 근거 F1 평균이 높고 3회 범위가 겹치지 않는다
  J1, K1, K2: 정확도 평균이 높고 3회 범위가 겹치지 않으며, 근거 F1 평균이 2%p 넘게 낮아지지 않는다
  공통  : 과잉 거절률이 10%p를 넘게 나빠지지 않는다

실행: python compare_v2.py H3 J1 [--split dev2]
"""
import argparse
import json

import config
from compare import per_question_f1

ACCURACY_JUDGED = {"J1", "K1", "K2"}


def per_question_accuracy(entry: dict) -> dict[str, float]:
    return {i: sum(bool(run["correct"]) for run in runs) / len(runs) for i, runs in entry["per_question"].items()}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("candidate")
    parser.add_argument("--split", default="dev2")
    args = parser.parse_args()
    report = json.loads((config.RESULTS_DIR / f"{args.split}_report.json").read_text(encoding="utf-8"))
    questions = {q["id"]: q for q in config.load_questions(args.split)}
    base, new = report["configs"][args.base], report["configs"][args.candidate]
    b, n = base["overall"], new["overall"]
    metric = "accuracy" if args.candidate in ACCURACY_JUDGED else "evidence_f1"

    checks = {
        f"{metric} 평균 상승": n[metric]["mean"] > b[metric]["mean"],
        f"{metric} 3회 범위 분리": n[metric]["min"] > b[metric]["max"],
        "과잉 거절 10%p 이내": (n["over_refusal"]["mean"] - b["over_refusal"]["mean"]) * 100 <= 10 + 1e-9,
    }
    if metric == "accuracy":
        checks["근거 F1 하락 2%p 이내"] = (b["evidence_f1"]["mean"] - n["evidence_f1"]["mean"]) * 100 <= 2 + 1e-9

    print(f"{args.base} -> {args.candidate} ({args.split}), 채택 지표: {metric}")
    for key in ("evidence_f1", "accuracy", "correct_refusal", "over_refusal"):
        print(f"  {key:<16}{b[key]['mean'] * 100:6.1f} ({b[key]['min'] * 100:.1f}~{b[key]['max'] * 100:.1f}) -> "
              f"{n[key]['mean'] * 100:6.1f} ({n[key]['min'] * 100:.1f}~{n[key]['max'] * 100:.1f})")
    for key in ("hit@3", "hit@50"):
        print(f"  {key:<16}{base['retrieval'][key] * 100:6.1f} -> {new['retrieval'][key] * 100:6.1f}")
    print("  유형별 (정확도 / 근거 F1)")
    for kind in sorted(base["by_type"]):
        x, y = base["by_type"][kind], new["by_type"][kind]
        print(f"    {kind:<13} n={x['n']:>3}  {x['accuracy']['mean'] * 100:5.1f} -> {y['accuracy']['mean'] * 100:5.1f}   "
              f"{x['evidence_f1']['mean'] * 100:5.1f} -> {y['evidence_f1']['mean'] * 100:5.1f}")
    for label, before, after in (("정확도", per_question_accuracy(base), per_question_accuracy(new)),
                                 ("근거 F1", per_question_f1(base, questions), per_question_f1(new, questions))):
        better = [i for i in before if after[i] > before[i] + 1e-9]
        worse = [i for i in before if after[i] < before[i] - 1e-9]
        print(f"  {label}: 좋아진 문항 {len(better)} {better}")
        print(f"  {label}: 나빠진 문항 {len(worse)} {worse}")
    for name, passed in checks.items():
        print(f"  [{'통과' if passed else '미달'}] {name}")
    print("  => 채택" if all(checks.values()) else "  => 채택하지 않음")


if __name__ == "__main__":
    main()
