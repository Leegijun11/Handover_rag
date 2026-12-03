"""구성(B0, C1, C2)을 실행해 답변을 저장한다.

  B0: 벡터 상위 3개를 근거로 답변, 답하면 검색 1위 1개를 인용 (현재 서비스 방식)
  C1: 자료 없이 모델 지식만으로 답변 (대조군)
  C2: 정답 근거 레코드를 직접 제공 (대조군, 답 있는 질문만)
  H1: B0에서 검색 순위만 벡터+BM25 결합으로 바꿈 (experiments.md)
  H2: B0의 벡터 상위 30개를 LLM 점수로 다시 정렬 (experiments.md)
  H3: H2의 답을 그대로 두고, 답을 뒷받침하는 자료를 골라 인용 (H2 실행 결과가 있어야 함)

챗봇 쪽 함수에는 질문 문장만 전달한다. C2만 예외로 정답 근거를 받는다.

  J1: H3와 같은 과정(재정렬 → 답변 → 인용 선택)을 J1 레코드로 실행 (PROTOCOL_v2.md)
  J2: J1 결과에서 시작해, 자료가 모자라면 검색어를 만들어 한 번 더 검색 (J1 실행 결과가 있어야 함)
  J2b: J2에서 "모자란가"의 판단만 항목별 확인으로 바꿈
  J3: J1의 상위 3개와 같은 대화·문서의 앞뒤 레코드를 함께 읽고 인용 (J1 실행 결과가 있어야 함)
  K1: J3과 같고 답변 모델만 다름 (J1 실행 결과가 있어야 함)
  K2: K1과 같고 답변 지시문만 다름 (J1 실행 결과가 있어야 함)
  K3: K1 결과에서 시작해, 읽은 자료에 빠진 것이 있으면 검색어를 단어 검색해 다시 답함 (K1 실행 결과가 있어야 함)

실행: python run.py --split dev --configs B0 C1 C2 --runs 3
"""
import argparse
import json

import config
import index
import llm

CONFIGS = ("B0", "C1", "C2", "H1", "H2", "H3", "J1", "J2", "J2b", "J3", "K1", "K2", "K3", "K4")
RETRIEVAL_CONFIGS = ("B0", "H1", "H2", "J1")  # 검색이 필요한 구성
BUILDS_ON = {"H3": "H2", "J2": "J1", "J2b": "J1", "J3": "J1", "K1": "J1", "K2": "J1", "K3": "K1", "K4": "K1"}
NEIGHBOR_CONFIGS = ("J3", "K1", "K2")  # 앞뒤 레코드를 함께 읽는 구성  # 앞선 구성의 같은 회차 결과에서 시작하는 구성


def refused(text: str) -> bool:
    return config.SENTINEL in text


def ask_with_context(question: str, evidence_ids: list[str], records: dict, model: str = config.ANSWER_MODEL,
                     system: str = config.ANSWER_SYSTEM) -> str:
    context = "\n\n".join(records[i]["text"] for i in evidence_ids)
    return llm.answer(system, config.ANSWER_USER.format(context=context, question=question), model)


def retrieve(names: list[str], questions: list[dict], records: dict) -> dict[str, dict[str, list[str]]]:
    """구성별, 질문별 상위 DIAGNOSTIC_TOP_K개 순위. 검색은 결과가 항상 같아 한 번만 계산한다."""
    wanted = [name for name in names if name in RETRIEVAL_CONFIGS]
    if not wanted:
        return {}
    matrix, ids = index.load_index()
    vectors = index.query_vectors([q["question"] for q in questions])
    lexical = None
    if "H1" in wanted:
        from lexical import Lexical

        lexical = Lexical(records)
    result = {name: {} for name in wanted}
    for q in questions:
        exclude = f"disc-{q['exclude_topic']}-" if "exclude_topic" in q else None
        vector = vectors[q["question"]]
        for name in ("B0", "H2", "J1"):  # H2·J1의 후보는 벡터 검색이고, 순위는 실행할 때 LLM이 바꾼다
            if name in wanted:
                result[name][q["id"]] = index.search(matrix, ids, vector, config.DIAGNOSTIC_TOP_K, exclude)
        if "H1" in wanted:
            from lexical import fuse

            rankings = [
                index.search(matrix, ids, vector, config.FUSION_DEPTH, exclude),
                lexical.search(q["question"], config.FUSION_DEPTH, exclude),
            ]
            result["H1"][q["id"]] = fuse(rankings, config.RRF_CONSTANT, config.DIAGNOSTIC_TOP_K)
    return result


def rerank(question: str, retrieved: list[str], records: dict) -> tuple[list[str], dict[str, int]]:
    candidates = retrieved[: config.RERANK_CANDIDATES]
    listing = "\n\n".join(
        f"### 자료 {n}\n{records[i]['text'][: config.RERANK_MAX_CHARS]}" for n, i in enumerate(candidates, 1)
    )
    rows = llm.score_candidates(config.RERANK_USER.format(question=question, candidates=listing))
    scores = {candidates[row["n"] - 1]: row["score"] for row in rows if 1 <= row["n"] <= len(candidates)}
    ordered = sorted(candidates, key=lambda i: -scores.get(i, 0))  # 안정 정렬: 동점은 원래 순위
    return ordered + retrieved[config.RERANK_CANDIDATES :], scores


def run_b0(question: str, retrieved: list[str], records: dict) -> dict:
    top = retrieved[: config.BASELINE_TOP_K]
    text = ask_with_context(question, top, records)
    answered = not refused(text)
    return {"answered": answered, "answer": text, "cited": top[:1] if answered else [], "retrieved": retrieved}


def cite(question: str, base: dict, records: dict, sources: list[str] | None = None) -> dict:
    """base(H2 결과)의 답은 그대로 두고 인용만 다시 고른다. sources를 주면 상위 3개 대신 그 안에서 고른다."""
    result = {key: base[key] for key in ("answered", "answer", "retrieved")}
    if not base["answered"]:
        return {**result, "cited": []}
    top = sources or base["retrieved"][: config.BASELINE_TOP_K]
    listing = "\n\n".join(f"### 자료 {n}\n{records[i]['text']}" for n, i in enumerate(top, 1))
    used = llm.select_sources(config.CITE_USER.format(question=question, answer=base["answer"], sources=listing))
    return {**result, "cited": [top[n - 1] for n in sorted(set(used)) if 1 <= n <= len(top)]}


def plan_once(user: str) -> tuple[str, dict]:
    """J2: LLM이 더 필요한지 한 번에 답한다. (검색어 또는 빈 문자열, 판단 기록)"""
    plan = llm.plan_search(user)
    return plan["query"].strip() if plan["need_more"] else "", {}


def plan_by_items(user: str, system: str = config.SECOND_ITEMS_SYSTEM) -> tuple[str, dict]:
    """J2b: 항목별 확인 결과에 없는 것이 있을 때만 검색어를 쓴다."""
    plan = llm.check_items(user, system)
    missing = any(not item["found"] for item in plan["items"])
    return plan["query"].strip() if missing else "", {"items": plan["items"]}


PLANNERS = {"J2": plan_once, "J2b": plan_by_items}


def second_search(q: dict, base: dict, records: dict, matrix, ids: list[str], planner) -> dict:
    """base(J1 결과)의 상위 자료가 모자라면 검색어를 만들어 한 번 더 찾고, 후보를 합쳐 다시 답한다."""
    question = q["question"]
    top = base["retrieved"][: config.BASELINE_TOP_K]
    listing = "\n\n".join(f"### 자료 {n}\n{records[i]['text']}" for n, i in enumerate(top, 1))
    query, note = planner(config.SECOND_USER.format(question=question, sources=listing))
    if not query:
        return {**base, "second_query": None, **note}
    exclude = f"disc-{q['exclude_topic']}-" if "exclude_topic" in q else None
    found = index.search(matrix, ids, llm.embed([query])[0], config.RERANK_CANDIDATES, exclude)
    kept = base["retrieved"][: config.SECOND_KEEP_FIRST]
    added = [i for i in found if i not in kept][: config.RERANK_CANDIDATES - len(kept)]
    ordered, scores = rerank(question, kept + added, records)
    rest = [i for i in base["retrieved"] if i not in ordered]
    answered = run_b0(question, (ordered + rest)[: config.DIAGNOSTIC_TOP_K], records)
    return {**cite(question, answered, records), "scores": scores, "second_query": query, **note}


def neighbor_index(groups: list[list[str]]) -> dict[str, tuple[list[str], int]]:
    return {i: (group, position) for group in groups for position, i in enumerate(group)}


def with_neighbors(top: list[str], places: dict, window: int) -> list[str]:
    """상위 레코드 순서대로, 각각의 앞뒤 window개를 묶음 안의 순서로 붙인다 (중복 제외)."""
    result: list[str] = []
    for i in top:
        group, position = places[i]
        result += [j for j in group[max(0, position - window) : position + window + 1] if j not in result]
    return result


def read_neighbors(question: str, base: dict, records: dict, places: dict,
                   model: str = config.ANSWER_MODEL, system: str = config.ANSWER_SYSTEM) -> dict:
    """base(J1 결과)의 상위 3개와 그 앞뒤 레코드를 읽고 다시 답한 뒤, 그 안에서 인용을 고른다."""
    context = with_neighbors(base["retrieved"][: config.BASELINE_TOP_K], places, config.NEIGHBOR_WINDOW)
    text = ask_with_context(question, context, records, model, system)
    answered = {"answered": not refused(text), "answer": text, "retrieved": base["retrieved"]}
    return {**cite(question, answered, records, context), "context": context}


def keyword_second_search(q: dict, base: dict, records: dict, places: dict, lexical, model: str,
                          check_system: str = config.SECOND_ITEMS_SYSTEM) -> dict:
    """base(K1 결과)가 읽은 자료에 빠진 것이 있으면, 검색어를 단어 검색해 후보에 넣고 다시 답한다."""
    question = q["question"]
    listing = "\n\n".join(f"### 자료 {n}\n{records[i]['text']}" for n, i in enumerate(base["context"], 1))
    query, note = plan_by_items(config.SECOND_USER.format(question=question, sources=listing), check_system)
    if not query:
        return {**base, "second_query": None, **note}
    exclude = f"disc-{q['exclude_topic']}-" if "exclude_topic" in q else None
    found = lexical.search(query, config.RERANK_CANDIDATES, exclude)
    kept = base["retrieved"][: config.SECOND_KEEP_FIRST]
    added = [i for i in found if i not in kept][: config.RERANK_CANDIDATES - len(kept)]
    ordered, scores = rerank(question, kept + added, records)
    retrieved = (ordered + [i for i in base["retrieved"] if i not in ordered])[: config.DIAGNOSTIC_TOP_K]
    result = read_neighbors(question, {"retrieved": retrieved}, records, places, model)
    return {**result, "scores": scores, "second_query": query, **note}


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

    corpora = {config.CONFIG_CORPUS.get(name, config.corpus_of(args.split)) for name in args.configs}
    if len(corpora) != 1:
        raise SystemExit(f"한 번에는 같은 자료를 쓰는 구성만 실행합니다: {sorted(corpora)}")
    config.select_corpus(corpora.pop())
    records = config.load_records()
    questions = config.load_questions(args.split)
    retrieved = retrieve(args.configs, questions, records)
    matrix, ids = index.load_index() if set(args.configs) & set(PLANNERS) else (None, [])
    places = neighbor_index(config.load_groups()) if set(args.configs) & {*NEIGHBOR_CONFIGS, "K3", "K4"} else {}
    keyword_index = None
    if set(args.configs) & {"K3", "K4"}:
        from lexical import Lexical

        keyword_index = Lexical(records)

    for name in args.configs:
        for run_number in range(1, args.runs + 1):
            path = config.RUNS_DIR / args.split / f"{name}_run{run_number}.jsonl"
            path.parent.mkdir(parents=True, exist_ok=True)
            done = set()
            if path.exists():
                done = {json.loads(line)["id"] for line in path.read_text(encoding="utf-8").splitlines()}
            todo = [q for q in questions if q["id"] not in done and (name != "C2" or q["answerable"])]
            print(f"{name} run{run_number}: {len(todo)}문항 (이미 완료 {len(done)})", flush=True)
            base = {}
            if name in BUILDS_ON:
                source = path.with_name(f"{BUILDS_ON[name]}_run{run_number}.jsonl")
                if not source.exists():
                    raise SystemExit(f"{name}에는 {source.name}이 필요합니다. {BUILDS_ON[name]}를 먼저 실행하세요.")
                base = {row["id"]: row for row in map(json.loads, source.read_text(encoding="utf-8").splitlines())}
            for q in todo:
                if name == "H3":
                    result = cite(q["question"], base[q["id"]], records)
                elif name in ("K3", "K4"):
                    check_system = config.SECOND_ITEMS_SYSTEM_K4 if name == "K4" else config.SECOND_ITEMS_SYSTEM
                    result = keyword_second_search(q, base[q["id"]], records, places, keyword_index,
                                                   config.CONFIG_ANSWER_MODEL[name], check_system)
                elif name in NEIGHBOR_CONFIGS:
                    model = config.CONFIG_ANSWER_MODEL.get(name, config.ANSWER_MODEL)
                    system = config.CONFIG_ANSWER_SYSTEM.get(name, config.ANSWER_SYSTEM)
                    result = read_neighbors(q["question"], base[q["id"]], records, places, model, system)
                elif name in PLANNERS:
                    result = second_search(q, base[q["id"]], records, matrix, ids, PLANNERS[name])
                elif name == "J1":
                    ordered, scores = rerank(q["question"], retrieved[name][q["id"]], records)
                    answered = run_b0(q["question"], ordered, records)
                    result = {**cite(q["question"], answered, records), "scores": scores}
                elif name == "H2":
                    ordered, scores = rerank(q["question"], retrieved[name][q["id"]], records)
                    result = {**run_b0(q["question"], ordered, records), "scores": scores}
                elif name in RETRIEVAL_CONFIGS:
                    result = run_b0(q["question"], retrieved[name][q["id"]], records)
                elif name == "C1":
                    result = run_c1(q["question"])
                else:
                    result = run_c2(q["question"], q["gold_evidence"], records)
                with path.open("a", encoding="utf-8") as file:
                    file.write(json.dumps({"id": q["id"], **result}, ensure_ascii=False) + "\n")
    print("실행 완료")


if __name__ == "__main__":
    main()
