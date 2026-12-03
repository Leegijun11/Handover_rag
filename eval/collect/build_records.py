"""수집한 원본 5종류를 통일 레코드로 변환한다.

레코드 형식 (Tellus와 같은 구조):
    {"evidence_id": str, "source": "pr|discussion|doc|minutes", "text": str, "meta": {...}}

- evidence_id: 정답 근거를 가리키는 고유 ID (규칙은 아래 각 함수 참고, 사람이 읽고 원본을 찾을 수 있게 한다)
- source     : 자료 종류
- text       : 검색과 답변에 쓰는 본문 (상태·작성자·날짜 같은 속성을 앞에 붙인다)
- meta       : 출처 URL, 작성자 등 (검색 본문에는 넣지 않는다)

실행: python build_records.py                       ->  eval/data/records/records.jsonl     (1차)
      python build_records.py --explicit-pr-status  ->  eval/data/records_j1/records.jsonl  (2차 J1)
"""
import argparse
import collections
import json
import re
from pathlib import Path

from common import EVAL_DIR, RAW_DIR, read_jsonl

OUTPUT = EVAL_DIR / "data" / "records" / "records.jsonl"
OUTPUT_J1 = EVAL_DIR / "data" / "records_j1" / "records.jsonl"
MAX_CHARS = 1800          # 문서 조각 크기 상한
MAX_RECORD_CHARS = 6000   # PR·토론 글 한 개의 길이 상한
URL_PATTERN = re.compile(r"https?://[^\s)>\]\"'`]+")
UNDERLINE = re.compile(r"^([=\-~^\"'`#*+._:])\1{2,}\s*$")
HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)


# ---------- 공통 ----------
def extract_links(text: str) -> list[str]:
    seen, links = set(), []
    for url in URL_PATTERN.findall(text):
        url = url.rstrip(".,;:")
        if url not in seen:
            seen.add(url)
            links.append(url)
    return links[:20]


def clip(text: str, limit: int = MAX_RECORD_CHARS) -> tuple[str, bool]:
    return (text, False) if len(text) <= limit else (text[:limit].rstrip() + "\n[...truncated]", True)


def heading_of(paragraph: str) -> str | None:
    lines = [line for line in paragraph.split("\n") if line.strip()]
    if len(lines) == 2 and UNDERLINE.match(lines[1]) and len(lines[1].strip()) >= len(lines[0].strip()):
        return lines[0].strip()
    if len(lines) == 3 and UNDERLINE.match(lines[0]) and UNDERLINE.match(lines[2]):
        return lines[1].strip()
    if len(lines) == 1 and re.match(r"^#{1,6}\s+\S", lines[0]):
        return lines[0].lstrip("#").strip()
    return None


def chunk_text(body: str, prefix: str) -> list[str]:
    """제목 단위로 문단을 모아 MAX_CHARS 안팎으로 자른다. 각 조각 앞에 prefix와 현재 제목을 붙인다."""
    paragraphs = [p.strip("\n") for p in re.split(r"\n\s*\n", body) if p.strip()]
    chunks, current, current_len = [], [], 0
    heading, chunk_heading = "", ""

    def flush():
        nonlocal current, current_len
        if current:
            label = f"{prefix} > {chunk_heading}" if chunk_heading else prefix
            chunks.append(f"[{label}]\n\n" + "\n\n".join(current))
        current, current_len = [], 0

    for paragraph in paragraphs:
        found = heading_of(paragraph)
        if found:
            if current_len >= 400:
                flush()
            heading = found
        pieces = [paragraph]
        if len(paragraph) > MAX_CHARS * 1.5:  # 긴 코드·로그는 줄 단위로 쪼갠다
            pieces, buffer = [], ""
            for line in paragraph.split("\n"):
                if len(buffer) + len(line) + 1 > MAX_CHARS and buffer:
                    pieces.append(buffer)
                    buffer = ""
                buffer += line + "\n"
            if buffer.strip():
                pieces.append(buffer)
        for piece in pieces:
            if current and current_len + len(piece) + 2 > MAX_CHARS:
                flush()
            if not current:
                chunk_heading = heading
            current.append(piece)
            current_len += len(piece) + 2
    flush()
    return chunks


def doc_records(chunks: list[str], base_id: str, meta: dict) -> list[dict]:
    records = []
    for index, text in enumerate(chunks, 1):
        records.append(
            {
                "evidence_id": f"{base_id}-c{index:02d}",
                "source": "doc",
                "text": text,
                "meta": {**meta, "chunk": index, "links": extract_links(text)},
            }
        )
    return records


# ---------- PR ----------
def pr_state_lines(status: str, closed_at: str | None, explicit: bool) -> tuple[str, str | None]:
    """(상태 줄, 날짜 줄). explicit이면 병합 여부가 말로 드러나게 적는다 (PROTOCOL_v2.md J1).

    병합한 PR은 GitHub에서 병합과 동시에 닫히므로 닫은 날이 병합일이다.
    """
    status_line = f"Status: {status}"
    if explicit and status == "closed":
        status_line = "Status: closed without merging (not merged)"
    label = "Merged" if explicit and status == "merged" else "Closed"
    return status_line, f"{label}: {closed_at[:10]}" if closed_at else None


def build_prs(explicit_status: bool = False) -> list[dict]:
    records = []
    for pr in read_jsonl(RAW_DIR / "prs" / "devguide_prs.jsonl"):
        status = "merged" if pr["merged"] else pr["state"]
        body, _ = clip(HTML_COMMENT.sub("", pr["body"]).strip())
        status_line, date_line = pr_state_lines(status, pr["closed_at"], explicit_status)
        header = [
            f"[PR #{pr['number']}] {pr['title']}",
            status_line,
            f"Author: {pr['user']}",
            f"Created: {pr['created_at'][:10]}",
        ]
        if date_line:
            header.append(date_line)
        if pr["labels"]:
            header.append("Labels: " + ", ".join(pr["labels"]))
        text = "\n".join(header) + ("\n\n" + body if body else "")
        records.append(
            {
                "evidence_id": f"pr-{pr['number']}",
                "source": "pr",
                "text": text,
                "meta": {
                    "origin": "python/devguide",
                    "title": pr["title"],
                    "url": pr["url"],
                    "author": pr["user"],
                    "created_at": pr["created_at"],
                    "status": status,
                    "links": extract_links(pr["body"]),
                },
            }
        )
    return records


# ---------- 토론 ----------
def build_discussions() -> list[dict]:
    records = []
    for topic in read_jsonl(RAW_DIR / "discourse" / "topics.jsonl"):
        for post in topic["posts"]:
            raw = post["raw"].strip()
            if not raw:
                continue
            body, _ = clip(raw)
            header = f"[Discussion · {topic['category']}] {topic['title']}\nPost {post['post_number']} by {post['username']} on {post['created_at'][:10]}"
            if post["reply_to"]:
                header += f" (reply to post {post['reply_to']})"
            records.append(
                {
                    "evidence_id": f"disc-{topic['topic_id']}-{post['post_number']}",
                    "source": "discussion",
                    "text": header + "\n\n" + body,
                    "meta": {
                        "origin": "discuss.python.org",
                        "title": topic["title"],
                        "url": f"{topic['url']}/{post['post_number']}",
                        "author": post["username"],
                        "created_at": post["created_at"],
                        "links": extract_links(raw),
                    },
                }
            )
    return records


# ---------- 문서 ----------
def build_devguide_docs() -> list[dict]:
    root = RAW_DIR / "repos" / "devguide"
    records = []
    for path in sorted(root.rglob("*.rst")):
        relative = path.relative_to(root).as_posix()
        if relative.startswith((".git", "_")) or "/_" in relative:
            continue
        body = path.read_text(encoding="utf-8", errors="replace")
        if len(body.strip()) < 50:
            continue
        base = "doc-devguide-" + re.sub(r"[^a-z0-9]+", "-", relative[:-4].lower()).strip("-")
        meta = {"origin": "python/devguide", "title": relative,
                "url": f"https://github.com/python/devguide/blob/main/{relative}"}
        records += doc_records(chunk_text(body, f"devguide: {relative}"), base, meta)
    return records


def build_peps() -> list[dict]:
    root = RAW_DIR / "repos" / "peps" / "peps"
    records = []
    for path in sorted(list(root.glob("pep-*.rst")) + list(root.glob("pep-*.txt"))):
        body = path.read_text(encoding="utf-8", errors="replace")
        header = {}
        for line in body.split("\n\n", 1)[0].splitlines():
            if ":" in line and not line.startswith(" "):
                key, value = line.split(":", 1)
                header[key.strip()] = value.strip()
        number = header.get("PEP", path.stem.split("-")[1]).lstrip("0") or "0"
        title = header.get("Title", path.stem)
        prefix = f"PEP {number}: {title} (Status: {header.get('Status', '?')}, Type: {header.get('Type', '?')})"
        meta = {"origin": "python/peps", "title": f"PEP {number}: {title}",
                "url": f"https://peps.python.org/pep-{int(number):04d}/"}
        records += doc_records(chunk_text(body, prefix), f"doc-pep-{int(number):04d}", meta)
    return records


# ---------- 회의록 대용 + 운영 문서 ----------
def build_steering_council() -> list[dict]:
    root = RAW_DIR / "repos" / "steering-council"
    records, used = [], collections.Counter()
    for path in sorted((root / "updates").glob("*.md")):
        text = path.read_text(encoding="utf-8", errors="replace")
        title_match = re.match(r"#\s+(.+)", text)
        document_title = title_match.group(1).strip() if title_match else path.stem
        sections = re.split(r"(?m)^##\s+", text)[1:]
        if not sections:  # '##'가 없는 파일: 날짜별 '#' 구조(2021) 또는 분기 요약 한 덩어리
            date_label = re.sub(r"[^a-z0-9]+", "-", re.split(r"_|-steering", path.stem)[0].lower()).strip("-")
            parts = re.split(r"(?m)^#\s+", text)[1:]
            if len(parts) > 1:
                document_title = f"Steering Council update {date_label}"
                sections = parts
            elif parts:
                sections = [parts[0]]  # 첫 줄(제목)이 heading, 나머지가 본문
        for section in sections:
            heading, _, content = section.partition("\n")
            heading = heading.strip()
            if not content.strip():
                continue
            slug = re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")
            if not re.match(r"\d{4}-\d{2}-\d{2}$", slug):  # 날짜 제목이 아닌 초기 업데이트: 파일 날짜 + 짧은 제목
                date_part = re.sub(r"[^a-z0-9]+", "-", re.split(r"_|-steering", path.stem)[0].lower()).strip("-")
                slug = f"{date_part}-{slug[:40].strip('-')}".strip("-")
            used[slug] += 1
            suffix = "" if used[slug] == 1 else f"-{used[slug]}"
            base_id = f"minutes-{slug}{suffix}"
            body = f"[{document_title} > {heading}]\n\n{content.strip()}"
            pieces = chunk_text(content, f"{document_title} > {heading}") if len(body) > MAX_CHARS * 1.5 else [body]
            for index, piece in enumerate(pieces, 1):
                records.append(
                    {
                        "evidence_id": base_id if len(pieces) == 1 else f"{base_id}-c{index:02d}",
                        "source": "minutes",
                        "text": piece,
                        "meta": {
                            "origin": "python/steering-council",
                            "title": f"{document_title} > {heading}",
                            "url": f"https://github.com/python/steering-council/blob/main/updates/{path.name}",
                            "links": extract_links(piece),
                        },
                    }
                )
    for relative in ["process/best-practices.md", "process/onboarding.md",
                     "process/standing-delegations.md", "CONTRIBUTING.md", "README.md"]:
        path = root / relative
        if not path.exists():
            continue
        base = "doc-sc-" + re.sub(r"[^a-z0-9]+", "-", relative[:-3].lower()).strip("-")
        meta = {"origin": "python/steering-council", "title": relative,
                "url": f"https://github.com/python/steering-council/blob/main/{relative}"}
        records += doc_records(chunk_text(path.read_text(encoding="utf-8", errors="replace"),
                                          f"steering-council: {relative}"), base, meta)
    return records


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--explicit-pr-status", action="store_true")
    args = parser.parse_args()
    output = OUTPUT_J1 if args.explicit_pr_status else OUTPUT
    builders = [lambda: build_prs(args.explicit_pr_status),
                build_discussions, build_devguide_docs, build_peps, build_steering_council]
    records = [record for builder in builders for record in builder()]

    ids = collections.Counter(record["evidence_id"] for record in records)
    duplicates = [key for key, count in ids.items() if count > 1]
    if duplicates:
        raise SystemExit(f"중복 evidence_id {len(duplicates)}개: {duplicates[:5]}")

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as file:
        for record in records:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(f"총 {len(records)}개 레코드 -> {output}")
    by_source = collections.defaultdict(list)
    for record in records:
        by_source[record["source"]].append(len(record["text"]))
    for source, lengths in sorted(by_source.items()):
        lengths.sort()
        print(f"  {source:<10} {len(lengths):>6}개 ({len(lengths) / len(records):5.1%}) "
              f"글자수 평균 {sum(lengths) // len(lengths)}, 중앙값 {lengths[len(lengths) // 2]}, 최대 {lengths[-1]}")
    by_origin = collections.Counter(record["meta"]["origin"] for record in records)
    print("  출처별:", dict(by_origin))


if __name__ == "__main__":
    main()
