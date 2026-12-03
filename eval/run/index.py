"""레코드 임베딩 색인과 벡터 검색.

OpenAI 임베딩은 길이가 1로 정규화되어 있어 내적 순위와 L2 거리 순위가 같다.
ChromaDB의 근사 검색 대신 numpy 정확 검색을 써서 매번 같은 결과가 나오게 한다.

실행: python index.py            (색인 생성, 중단 후 다시 실행하면 이어서 한다)
      python index.py --estimate (API 호출 없이 규모만 확인)
      python index.py --corpus python_j1 --reuse python
          (본문이 같은 레코드와 질문 임베딩은 가져오고, 바뀐 레코드만 새로 임베딩)
"""
import argparse
import hashlib
import json

import numpy as np

import config
import llm

BATCH = 100
CHECKPOINT_EVERY = 20


def records_hash() -> str:
    return hashlib.sha256(config.RECORDS_PATH.read_bytes()).hexdigest()


def _paths():
    return (config.INDEX_DIR / "embeddings.npy", config.INDEX_DIR / "ids.json", config.INDEX_DIR / "meta.json")


def _save(matrix: np.ndarray, ids: list[str], digest: str) -> None:
    vectors, id_file, meta = _paths()
    config.INDEX_DIR.mkdir(parents=True, exist_ok=True)
    np.save(vectors, matrix)
    id_file.write_text(json.dumps(ids), encoding="utf-8")
    meta.write_text(json.dumps({"records_sha256": digest, "model": config.EMBEDDING_MODEL}), encoding="utf-8")


def load_index(require_complete: bool = True) -> tuple[np.ndarray | None, list[str]]:
    vectors, id_file, meta = _paths()
    if not meta.exists():
        if require_complete:
            raise SystemExit("색인이 없습니다. 먼저 python index.py 를 실행하세요.")
        return None, []
    info = json.loads(meta.read_text(encoding="utf-8"))
    if info["records_sha256"] != records_hash() or info["model"] != config.EMBEDDING_MODEL:
        raise SystemExit(f"색인이 현재 records.jsonl 또는 모델과 다릅니다. {config.INDEX_DIR} 를 지우고 다시 만드세요.")
    matrix, ids = np.load(vectors), json.loads(id_file.read_text(encoding="utf-8"))
    if require_complete and len(ids) != len(config.load_records()):
        raise SystemExit("색인이 완성되지 않았습니다. python index.py 를 다시 실행하세요.")
    return matrix, ids


def build() -> None:
    records = config.load_records()
    digest = records_hash()
    matrix, ids = load_index(require_complete=False)
    chunks = [] if matrix is None else [matrix]
    done = set(ids)
    todo = [i for i in records if i not in done]
    print(f"레코드 {len(records)}개 중 {len(todo)}개 임베딩", flush=True)
    for number, start in enumerate(range(0, len(todo), BATCH), 1):
        batch = todo[start : start + BATCH]
        vectors = llm.embed([records[i]["text"] for i in batch])
        chunks.append(np.asarray(vectors, dtype=np.float32))
        ids += batch
        if number % CHECKPOINT_EVERY == 0 or start + BATCH >= len(todo):
            chunks = [np.vstack(chunks)]
            _save(chunks[0], ids, digest)
            print(f"  {len(ids)}/{len(records)}", flush=True)
    print("색인 완료")


def build_from(source: str) -> None:
    """source 색인에서 본문이 같은 레코드의 임베딩을 가져온다. 순서는 source와 같게 해 동점 처리도 같게 한다."""
    target = (config.RECORDS_PATH, config.INDEX_DIR)
    config.select_corpus(source)
    old_matrix, old_ids = load_index()
    old_records = config.load_records()
    query_cache = (config.INDEX_DIR / "query_cache.json").read_text(encoding="utf-8")
    config.RECORDS_PATH, config.INDEX_DIR = target
    records = config.load_records()
    if set(records) != set(old_ids):
        raise SystemExit("두 자료의 레코드 ID가 다릅니다.")
    if _paths()[2].exists():
        raise SystemExit(f"이미 색인이 있습니다: {config.INDEX_DIR}")
    matrix = old_matrix.copy()
    changed = [n for n, i in enumerate(old_ids) if records[i]["text"] != old_records[i]["text"]]
    print(f"레코드 {len(old_ids)}개 중 {len(changed)}개만 새로 임베딩", flush=True)
    for start in range(0, len(changed), BATCH):
        rows = changed[start : start + BATCH]
        matrix[rows] = np.asarray(llm.embed([records[old_ids[n]]["text"] for n in rows]), dtype=np.float32)
    _save(matrix, old_ids, records_hash())
    (config.INDEX_DIR / "query_cache.json").write_text(query_cache, encoding="utf-8")
    print("색인 완료")


def search(matrix: np.ndarray, ids: list[str], query: list[float], k: int, exclude_prefix: str | None = None) -> list[str]:
    scores = matrix @ np.asarray(query, dtype=np.float32)
    order = np.argsort(-scores, kind="stable")
    hits = []
    for position in order:
        evidence_id = ids[position]
        if exclude_prefix and evidence_id.startswith(exclude_prefix):
            continue
        hits.append(evidence_id)
        if len(hits) == k:
            break
    return hits


def query_vectors(questions: list[str]) -> dict[str, list[float]]:
    """질문 임베딩은 한 번만 계산해 저장한다."""
    path = config.INDEX_DIR / "query_cache.json"
    cache = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    missing = [q for q in questions if q not in cache]
    for start in range(0, len(missing), BATCH):
        batch = missing[start : start + BATCH]
        cache.update(zip(batch, llm.embed(batch)))
    if missing:
        config.INDEX_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cache), encoding="utf-8")
    return cache


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--estimate", action="store_true")
    parser.add_argument("--corpus", choices=list(config.CORPORA), default="python")
    parser.add_argument("--reuse", choices=list(config.CORPORA))
    args = parser.parse_args()
    config.select_corpus(args.corpus)
    if args.estimate:
        records = config.load_records()
        characters = sum(len(r["text"]) for r in records.values())
        tokens = characters / 3.6
        print(f"레코드 {len(records)}개, {characters:,}자, 약 {tokens / 1e6:.1f}M 토큰, 약 ${tokens / 1e6 * 0.02:.2f}")
        return
    if args.reuse:
        build_from(args.reuse)
    else:
        build()


if __name__ == "__main__":
    main()
