"""저장된 실행 결과를 PROTOCOL.md 4장의 지표로 채점한다.

실행: python score.py --split dev              (LLM 채점 포함)
      python score.py --split dev --no-judge   (API 호출 없이 근거·거절·검색 지표만)
결과: eval/results/<split>_report.json, 화면에 요약 표
"""
import argparse
import hashlib
import json
from collections import defaultdict

import config
import llm

HIT_KS = (3, 10, 50)


# ---------- 지표 계산 (순수 함수) ----------
def evidence_f1(cited: list[str], gold: list[str]) -> float:
    """답 없는 질문(gold 없음)은 아무것도 인용하지 않으면 1."""
    cited_set, gold_set = set(cited), set(gold)
    if not gold_set:
        return 1.0 if not cited_set else 0.0
    overlap = len(cited_set & gold_set)
    if overlap == 0:
        return 0.0
    precision, recall = overlap / len(cited_set), overlap / len(gold_set)
    return 2 * precision * recall / (precision + recall)


def mean(values) -> float | None:
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def summarize_run(rows: list[dict], questions: dict) -> dict:
    """rows: [{id, answered, cited, correct}] -> 지표."""
    answerable = [r for r in rows if questions[r["id"]]["answerable"]]
    unanswerable = [r for r in rows if not questions[r["id"]]["answerable"]]
    return {
        "n": len(rows),
        "evidence_f1": mean(evidence_f1(r["cited"], questions[r["id"]]["gold_evidence"]) for r in rows),
        "accuracy": mean(r["correct"] for r in rows),
        "correct_refusal": mean(not r["answered"] for r in unanswerable),
        "over_refusal": mean(not r["answered"] for r in answerable),
    }


def id_prefix(evidence_id: str) -> str:
    return evidence_id.split("-", 1)[0]  # pr, disc, minutes, doc


def to_documents(row: dict, records: dict) -> dict:
    """조각 ID를 문서 ID로 바꾼다 (다른 회사 자료: 정답이 문서 단위). 순서와 개수는 유지한다."""
    document = lambda i: records[i]["meta"].get("doc_id", i)
    changed = {**row, "cited": [document(i) for i in row["cited"]]}
    if "retrieved" in row:
        changed["retrieved"] = [document(i) for i in row["retrieved"]]
    return changed


def retrieval_diagnostics(rows: list[dict], questions: dict, source_of=id_prefix) -> dict:
    answerable = [r for r in rows if questions[r["id"]]["answerable"]]
    result = {}
    for k in HIT_KS:
        hits, recalls = [], []
        for r in answerable:
            gold = set(questions[r["id"]]["gold_evidence"])
            found = gold & set(r["retrieved"][:k])
            hits.append(bool(found))
            recalls.append(len(found) / len(gold))
        result[f"hit@{k}"] = mean(hits)
        result[f"recall@{k}"] = mean(recalls)
    share = defaultdict(int)
    for r in rows:
        for evidence_id in r["retrieved"][: config.BASELINE_TOP_K]:
            share[source_of(evidence_id)] += 1
    total = sum(share.values())
    result["top3_source_share"] = {key: value / total for key, value in sorted(share.items())}
    by_source = defaultdict(list)
    for r in answerable:
        gold = questions[r["id"]]["gold_evidence"]
        for source in {source_of(g) for g in gold}:
            for k in HIT_KS:
                found = any(g in r["retrieved"][:k] for g in gold if source_of(g) == source)
                by_source[(source, k)].append(found)
    result["hit_by_gold_source"] = {
        source: {"n": len(by_source[(source, HIT_KS[0])]), **{f"hit@{k}": mean(by_source[(source, k)]) for k in HIT_KS}}
        for source in sorted({key[0] for key in by_source})
    }
    return result


def average(items: list):
    """같은 구조의 진단 결과 여러 개를 항목별로 평균한다 (실행마다 순위가 달라지는 구성용)."""
    if isinstance(items[0], dict):
        keys = {key for item in items for key in item}
        return {key: average([item[key] for item in items if key in item]) for key in sorted(keys)}
    return items[0] if all(item == items[0] for item in items) else sum(items) / len(items)


# ---------- 채점 ----------
def judge_prompt(question: dict, answer: str, records: dict) -> str:
    parts = [f"Question:\n{question['question']}", f"Reference answer:\n{question['reference_answer']}"]
    gold = question["gold_evidence"]
    if len(gold) >= 3 and question.get("reference_items", True):  # 목록형: 근거의 첫 줄을 함께 준다
        parts.append("Reference items:\n" + "\n".join(f"- {records[g]['text'].splitlines()[0]}" for g in gold))
    parts.append(f"Chatbot answer:\n{answer}")
    return "\n\n".join(parts)


def judge_key(prompt: str) -> str:
    """채점 모델·추론 강도·지시문·입력이 모두 같을 때만 같은 키."""
    return hashlib.sha256(
        f"{config.JUDGE_MODEL}\n{config.JUDGE_REASONING_EFFORT}\n{config.JUDGE_SYSTEM}\n{prompt}".encode()
    ).hexdigest()


class JudgeCache:
    def __init__(self):
        self.path = config.RUNS_DIR / "judge_cache.jsonl"
        self.items = {}
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                self.items[row["key"]] = row

    def verdict(self, question: dict, answer: str, records: dict, origin: str) -> bool:
        prompt = judge_prompt(question, answer, records)
        key = judge_key(prompt)
        if key not in self.items:
            result = llm.judge(prompt)
            row = {"key": key, "id": question["id"], "origin": origin, "model": config.JUDGE_MODEL,
                   "prompt": prompt, "correct": result["correct"], "reason": result["reason"]}
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as file:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
            self.items[key] = row
        return self.items[key]["correct"]


def grade(row: dict, question: dict, records: dict, cache: JudgeCache | None, origin: str) -> bool | None:
    if cache is None or "reference_answer" not in question:
        return None  # 채점하지 않으면 정확도 자체를 내지 않는다 (거절한 것만 세면 왜곡된다)
    if not question["answerable"]:
        return not row["answered"]  # 답 없는 질문은 거절하면 맞음
    if not row["answered"]:
        return False
    return cache.verdict(question, row["answer"], records, origin)


def spread(values: list) -> dict | None:
    values = [v for v in values if v is not None]
    if not values:
        return None
    return {"mean": sum(values) / len(values), "min": min(values), "max": max(values)}


def aggregate(runs: list[list[dict]], questions: dict) -> dict:
    summaries = [summarize_run(rows, questions) for rows in runs]
    return {"runs": len(runs), "n": summaries[0]["n"],
            **{key: spread([s[key] for s in summaries]) for key in
               ("evidence_f1", "accuracy", "correct_refusal", "over_refusal")}}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=list(config.QUESTION_FILES), default="dev")
    parser.add_argument("--no-judge", action="store_true")
    args = parser.parse_args()
    config.select_corpus(config.corpus_of(args.split))
    records = config.load_records()
    questions = {q["id"]: q for q in config.load_questions(args.split)}
    by_document = config.corpus_of(args.split) == "company"
    source_of = id_prefix
    if by_document:
        sources = {r["meta"]["doc_id"]: r["source"] for r in records.values()}
        source_of = sources.__getitem__
    cache = None if args.no_judge else JudgeCache()

    graded: dict[str, list[list[dict]]] = {}
    for path in sorted((config.RUNS_DIR / args.split).glob("*_run*.jsonl")):
        name = path.stem.rsplit("_run", 1)[0]
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        expected = {i for i, q in questions.items() if name != "C2" or q["answerable"]}
        if {r["id"] for r in rows} != expected:
            raise SystemExit(f"{path.name}: 문항이 모자라거나 남습니다 ({len(rows)}/{len(expected)}). run.py를 다시 실행하세요.")
        for row in rows:
            row["correct"] = grade(row, questions[row["id"]], records, cache, f"{args.split}/{path.stem}")
        if by_document:
            rows = [to_documents(row, records) for row in rows]
        graded.setdefault(name, []).append(rows)
        print(f"채점: {path.name}", flush=True)
    if not graded:
        raise SystemExit("실행 결과가 없습니다.")

    report = {"split": args.split, "judge": None if args.no_judge else config.JUDGE_MODEL, "configs": {}}
    memory_solvable = set()
    if "C1" in graded:  # 자료 없이 과반의 실행에서 맞힌 답 있는 질문
        wins = defaultdict(int)
        for rows in graded["C1"]:
            for r in rows:
                if questions[r["id"]]["answerable"] and r["correct"]:
                    wins[r["id"]] += 1
        memory_solvable = {i for i, count in wins.items() if count * 2 > len(graded["C1"])}
    report["memory_solvable"] = sorted(memory_solvable)

    groups = {
        "single_gold": lambda q: len(q["gold_evidence"]) == 1,
        "multi_gold": lambda q: len(q["gold_evidence"]) >= 2,
        "excluding_memory_solvable": lambda q: q["id"] not in memory_solvable,
    }
    for name, runs in graded.items():
        entry = {"overall": aggregate(runs, questions), "by_type": {}, "groups": {}}
        for kind in sorted({q["type"] for q in questions.values()}):
            subset = [[r for r in rows if questions[r["id"]]["type"] == kind] for rows in runs]
            if subset[0]:
                entry["by_type"][kind] = aggregate(subset, questions)
        for label, keep in groups.items():
            subset = [[r for r in rows if keep(questions[r["id"]])] for rows in runs]
            if subset[0]:
                entry["groups"][label] = aggregate(subset, questions)
        if "retrieved" in runs[0][0]:
            entry["retrieval"] = average([retrieval_diagnostics(rows, questions, source_of) for rows in runs])
        entry["per_question"] = {
            r["id"]: [{"answered": x["answered"], "correct": x["correct"], "cited": x["cited"]}
                      for rows in runs for x in rows if x["id"] == r["id"]]
            for r in runs[0]
        }
        report["configs"][name] = entry

    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    output = config.RESULTS_DIR / f"{args.split}_report.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    def show(value):
        if value is None:
            return "-"
        return f"{value['mean'] * 100:5.1f} ({value['min'] * 100:.1f}~{value['max'] * 100:.1f})"

    print(f"\n{'구성':<6}{'문항':>5}  {'근거 F1':<20}{'정확도':<20}{'올바른 거절':<20}{'과잉 거절':<20}")
    for name, entry in report["configs"].items():
        o = entry["overall"]
        evidence = "-" if name in ("C1", "C2") else show(o["evidence_f1"])  # 대조군은 인용하지 않는다
        print(f"{name:<6}{o['n']:>5}  {evidence:<20}{show(o['accuracy']):<20}"
              f"{show(o['correct_refusal']):<20}{show(o['over_refusal']):<20}")
        if "retrieval" in entry:
            r = entry["retrieval"]
            print("       " + "  ".join(f"hit@{k} {r[f'hit@{k}'] * 100:.1f} / recall@{k} {r[f'recall@{k}'] * 100:.1f}" for k in HIT_KS))
            print("       top3 자료 비율:", {k: f"{v * 100:.0f}%" for k, v in r["top3_source_share"].items()})
            for source, values in r["hit_by_gold_source"].items():
                print(f"       정답이 {source:<8} (n={values['n']:>2}): " +
                      "  ".join(f"hit@{k} {values[f'hit@{k}'] * 100:.0f}" for k in HIT_KS))
    print(f"\n기억으로 풀린 질문: {len(memory_solvable)}개 {sorted(memory_solvable)}")
    print(f"저장: {output}")


if __name__ == "__main__":
    main()
