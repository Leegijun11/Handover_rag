"""레코드마다 같은 대화·문서에 속한 레코드의 묶음을 만든다 (PROTOCOL_v2.md J3).

자료 종류에 따른 차이는 여기에서만 처리한다. 챗봇 쪽 코드는 묶음 목록만 읽는다.
  - 토론: 같은 글타래의 글
  - 문서, 회의록: 같은 파일(원본 URL)의 조각과 항목
  - PR: 레코드 하나가 전부
묶음 안의 순서는 records.jsonl의 순서(글 번호, 조각 번호 순)다.

실행: python build_groups.py <records.jsonl>  ->  같은 폴더의 groups.json ([[evidence_id, ...], ...])
"""
import json
import sys
from pathlib import Path


def group_key(record: dict) -> str:
    if record["source"] == "pr":
        return record["evidence_id"]
    url = record["meta"]["url"]
    return url.rsplit("/", 1)[0] if record["source"] == "discussion" else url


def main() -> None:
    path = Path(sys.argv[1])
    groups: dict[str, list[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        groups.setdefault(group_key(record), []).append(record["evidence_id"])
    output = path.with_name("groups.json")
    output.write_text(json.dumps(list(groups.values()), ensure_ascii=False), encoding="utf-8")
    sizes = sorted(len(v) for v in groups.values())
    print(f"묶음 {len(sizes)}개 (레코드 {sum(sizes)}개, 가장 큰 묶음 {sizes[-1]}) -> {output}")


if __name__ == "__main__":
    main()
