""""처음 보는 회사" 시험 자료를 만든다 (PROTOCOL.md 9.2).

EnterpriseRAG-Bench (onyx-dot-app, MIT, 합성 데이터)의 parquet 두 개를 읽어
  - 모든 정답 문서 + 원본의 자료 종류 비율대로 뽑은 방해 문서 = 20,000개 (시드 42)
  - 문서를 build_records.py와 같은 방식으로 조각낸 통일 레코드
  - High Level 유형을 뺀 질문
을 eval/data/external/enterpriserag/ 에 저장한다 (git 제외).

받는 곳: https://huggingface.co/datasets/onyx-dot-app/EnterpriseRAG-Bench
  data/documents/test.parquet -> documents.parquet, data/questions/test.parquet -> questions.parquet
실행: ../.venv/Scripts/python build_enterprise.py
"""
import collections
import json
import random

import pyarrow.parquet as pq

from build_records import MAX_RECORD_CHARS, chunk_text, extract_links
from common import EVAL_DIR

FOLDER = EVAL_DIR / "data" / "external" / "enterpriserag"
TOTAL_DOCUMENTS = 20_000
SEED = 42
EXCLUDED_TYPE = "high_level"      # 정답 문서가 정의되지 않은 유형
UNANSWERABLE_TYPE = "info_not_found"


def allocate(counts: dict[str, int], total: int) -> dict[str, int]:
    """counts 비율대로 total을 정수로 나눈다 (나머지가 큰 순서로 하나씩)."""
    whole = sum(counts.values())
    exact = {key: total * value / whole for key, value in counts.items()}
    result = {key: int(value) for key, value in exact.items()}
    for key in sorted(counts, key=lambda k: (result[k] - exact[k], k))[: total - sum(result.values())]:
        result[key] += 1
    return result


def split_document(title: str, source: str, content: str) -> list[str]:
    chunks = []
    for chunk in chunk_text(content, f"{source}: {title}") or [f"[{source}: {title}]"]:
        # 줄바꿈 없는 아주 긴 문단은 글자 수로 한 번 더 자른다 (임베딩 입력 한도)
        chunks += [chunk[i : i + MAX_RECORD_CHARS] for i in range(0, len(chunk), MAX_RECORD_CHARS)]
    return chunks


def main() -> None:
    questions = pq.read_table(FOLDER / "questions.parquet").to_pylist()
    gold = {doc for row in questions for doc in (row["expected_doc_ids"] or [])}

    documents = pq.ParquetFile(FOLDER / "documents.parquet")
    by_source = collections.defaultdict(list)
    for batch in documents.iter_batches(batch_size=20_000, columns=["doc_id", "source_type"]):
        data = batch.to_pydict()
        for doc_id, source in zip(data["doc_id"], data["source_type"]):
            by_source[source].append(doc_id)

    distractor_total = max(TOTAL_DOCUMENTS - len(gold), 0) or 4 * len(gold)
    quota = allocate({source: len(ids) for source, ids in by_source.items()}, distractor_total)
    rng = random.Random(SEED)
    selected = set(gold)
    for source in sorted(by_source):
        pool = sorted(set(by_source[source]) - gold)
        selected.update(rng.sample(pool, quota[source]))

    records, found = [], set()
    # 원본에는 같은 doc_id를 가진 다른 문서가 드물게 있다. 조각 번호를 doc_id별로 이어서 매겨 모두 남긴다.
    chunk_count = collections.Counter()
    for batch in documents.iter_batches(batch_size=5_000, columns=["doc_id", "source_type", "title", "content"]):
        for row in batch.to_pylist():
            if row["doc_id"] not in selected:
                continue
            found.add(row["doc_id"])
            for text in split_document(row["title"] or "", row["source_type"], row["content"] or ""):
                chunk_count[row["doc_id"]] += 1
                records.append(
                    {
                        "evidence_id": f"{row['doc_id']}-c{chunk_count[row['doc_id']]:02d}",
                        "source": row["source_type"],
                        "text": text,
                        "meta": {"origin": "EnterpriseRAG-Bench", "doc_id": row["doc_id"], "title": row["title"],
                                 "links": extract_links(text)},
                    }
                )
    missing = selected - found
    if missing or gold - found:
        raise SystemExit(f"문서를 찾지 못함: {len(missing)}개")
    records.sort(key=lambda record: record["evidence_id"])
    if len({record["evidence_id"] for record in records}) != len(records):
        raise SystemExit("중복 evidence_id가 있습니다")

    rows = []
    for row in questions:
        if row["question_type"] == EXCLUDED_TYPE:
            continue
        answerable = row["question_type"] != UNANSWERABLE_TYPE
        rows.append(
            {
                "id": row["question_id"],
                "question": row["question"],
                "type": row["question_type"],
                "answerable": answerable,
                "gold_evidence": list(row["expected_doc_ids"] or []) if answerable else [],
                "reference_answer": row["gold_answer"],
                "reference_items": False,
            }
        )
    if any(row["answerable"] and not row["gold_evidence"] for row in rows):
        raise SystemExit("답 있는 질문에 정답 문서가 없습니다")

    for name, items in (("records.jsonl", records), ("questions.jsonl", rows)):
        with (FOLDER / name).open("w", encoding="utf-8") as file:
            for item in items:
                file.write(json.dumps(item, ensure_ascii=False) + "\n")
    characters = sum(len(record["text"]) for record in records)
    print(f"문서 {len(found)}개 (정답 {len(gold)}) -> 조각 {len(records)}개, {characters:,}자")
    print("자료 종류별 문서 수:", dict(collections.Counter(r["source"] for r in {r['meta']['doc_id']: r for r in records}.values())))
    print(f"질문 {len(rows)}개 (답 없음 {sum(not r['answerable'] for r in rows)})")


if __name__ == "__main__":
    main()
