"""PR 수집: python/devguide의 PR 전체를 목록 API로 가져온다 (제목, 본문, 상태, 라벨, 작성자).

목록 API 한 번에 100개라 약 15회면 끝난다 (비인증 한도 60회/시간).
리뷰 댓글은 PR마다 호출이 필요해 수집하지 않는다 (README 한계로 기록).
GITHUB_TOKEN 환경변수가 있으면 사용한다.
"""
import os

from common import RAW_DIR, append_jsonl, get_json

REPO = "python/devguide"
OUTPUT = RAW_DIR / "prs" / "devguide_prs.jsonl"


def main() -> None:
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if OUTPUT.exists():
        OUTPUT.unlink()

    page = 1
    total = 0
    while True:
        url = f"https://api.github.com/repos/{REPO}/pulls?state=all&per_page=100&page={page}"
        items = get_json(url, headers=headers, delay=0.5)
        if not items:
            break
        for item in items:
            append_jsonl(
                OUTPUT,
                {
                    "number": item["number"],
                    "title": item["title"],
                    "body": item.get("body") or "",
                    "state": item["state"],
                    "merged": item.get("merged_at") is not None,
                    "draft": item.get("draft", False),
                    "user": (item.get("user") or {}).get("login"),
                    "labels": [label["name"] for label in item.get("labels", [])],
                    "created_at": item["created_at"],
                    "closed_at": item.get("closed_at"),
                    "url": item["html_url"],
                },
            )
        total += len(items)
        print(f"page {page}: 누적 {total}", flush=True)
        page += 1
    print(f"완료: PR {total}개 -> {OUTPUT}")


if __name__ == "__main__":
    main()
