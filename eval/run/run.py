"""구성(B0, C1, C2)을 실행해 답변을 저장한다.

  B0: 벡터 상위 3개를 근거로 답변, 답하면 검색 1위 1개를 인용 (현재 서비스 방식)
  C1: 자료 없이 모델 지식만으로 답변 (대조군)
  C2: 정답 근거 레코드를 직접 제공 (대조군, 답 있는 질문만)

챗봇 쪽 함수에는 질문 문장만 전달한다. C2만 예외로 정답 근거를 받는다.

실행: python run.py --split dev --configs B0 C1 C2 --runs 3
"""
import argparse
import json

import config
import index
import llm

CONFIGS = ("B0", "C1", "C2")


def refused(text: str) -> bool:
    return config.SENTINEL in text


def ask_with_context(question: str, evidence_ids: list[str], records: dict) -> str:
    context = "\n\n".join(records[i]["text"] for i in evidence_ids)
    return llm.answer(config.ANSWER_SYSTEM, config.ANSWER_USER.format(context=context, question=question))


def run_b0(question: str, retrieved: list[str], records: dict) -> dict:
    top = retrieved[: config.BASELINE_TOP_K]
    text = ask_with_context(question, top, records)
    answered = not refused(text)
    return {"answered": answered, "answer": text, "cited": top[:1] if answered else [], "retrieved": retrieved}


def run_c1(question: str) -> dict:
    text = llm.answer(config.CLOSED_BOOK_SYSTEM, question)
    return {"answered": not refused(text), "answer": text, "cited": []}


def run_c2(question: str, gold: list[str], records: dict) -> dict:
    text = ask_with_context(question, gold, records)
    return {"answered": not refused(text), "answer": text, "cited": []}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=list(config.QUESTION_FILES), default="dev")
    parser.add_argument("--configs", nargs="+", choices=CONFIGS, default=list(CONFIGS))
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--allow-final", action="store_true", help="final/unseen 실행 허용 (마지막에만)")
    args = parser.parse_args()
    if args.split in config.PROTECTED_SPLITS and not args.allow_final:
        raise SystemExit(f"'{args.split}'는 구성을 확정한 뒤에만 실행합니다. 정말이면 --allow-final")

    records = config.load_records()
    questions = config.load_questions(args.split)
    retrieved = {}
    if "B0" in args.configs:
        matrix, ids = index.load_index()
        vectors = index.query_vectors([q["question"] for q in questions])
        for q in questions:
            exclude = f"disc-{q['exclude_topic']}-" if "exclude_topic" in q else None
            retrieved[q["id"]] = index.search(matrix, ids, vectors[q["question"]], config.DIAGNOSTIC_TOP_K, exclude)

    for name in args.configs:
        for run_number in range(1, args.runs + 1):
            path = config.RUNS_DIR / args.split / f"{name}_run{run_number}.jsonl"
            path.parent.mkdir(parents=True, exist_ok=True)
            done = set()
            if path.exists():
                done = {json.loads(line)["id"] for line in path.read_text(encoding="utf-8").splitlines()}
            todo = [q for q in questions if q["id"] not in done and (name != "C2" or q["answerable"])]
            print(f"{name} run{run_number}: {len(todo)}문항 (이미 완료 {len(done)})", flush=True)
            for q in todo:
                if name == "B0":
                    result = run_b0(q["question"], retrieved[q["id"]], records)
                elif name == "C1":
                    result = run_c1(q["question"])
                else:
                    result = run_c2(q["question"], q["gold_evidence"], records)
                with path.open("a", encoding="utf-8") as file:
                    file.write(json.dumps({"id": q["id"], **result}, ensure_ascii=False) + "\n")
    print("실행 완료")


if __name__ == "__main__":
    main()
