"""대화 수집 (Slack 대용): discuss.python.org의 공개 토론을 가져온다.

- 카테고리: Core Workflow(8), Documentation(26)  -- 절차·문서 중심이라 비전문가도 읽고 검수 가능
- 토픽마다 글 본문(raw)을 저장한다. 글이 많은 토픽은 앞 MAX_POSTS개만 저장하고 truncated 표시.
- 요청 간격 1.2초. 이미 저장한 토픽은 건너뛰므로 중단 후 다시 실행해도 된다.
"""
from common import RAW_DIR, append_jsonl, get_json, read_jsonl

BASE = "https://discuss.python.org"
CATEGORIES = {8: "core-workflow", 26: "documentation"}
MAX_POSTS = 100
DELAY = 1.2
OUTPUT = RAW_DIR / "discourse" / "topics.jsonl"


def list_topics(category_id: int, slug: str) -> list[dict]:
    topics, page = [], 0
    while True:
        data = get_json(f"{BASE}/c/{slug}/{category_id}.json?page={page}", delay=DELAY)
        batch = data["topic_list"]["topics"]
        if not batch:
            break
        topics.extend(batch)
        page += 1
    return topics


def fetch_posts(topic_id: int) -> tuple[dict, list[dict], bool]:
    topic = get_json(f"{BASE}/t/{topic_id}.json?include_raw=1", delay=DELAY)
    posts = list(topic["post_stream"]["posts"])
    stream = topic["post_stream"]["stream"]
    have = {post["id"] for post in posts}
    missing = [post_id for post_id in stream if post_id not in have][: max(0, MAX_POSTS - len(posts))]
    for start in range(0, len(missing), 20):
        chunk = missing[start : start + 20]
        query = "&".join(f"post_ids[]={post_id}" for post_id in chunk)
        data = get_json(f"{BASE}/t/{topic_id}/posts.json?{query}&include_raw=1", delay=DELAY)
        posts.extend(data["post_stream"]["posts"])
    posts.sort(key=lambda post: post["post_number"])
    truncated = len(stream) > len(posts)
    return topic, posts[:MAX_POSTS], truncated


def main() -> None:
    done = {row["topic_id"] for row in read_jsonl(OUTPUT)}
    for category_id, slug in CATEGORIES.items():
        topics = list_topics(category_id, slug)
        print(f"[{slug}] 토픽 {len(topics)}개 (이미 저장 {len(done)}개)", flush=True)
        for index, summary in enumerate(topics, 1):
            if summary["id"] in done:
                continue
            topic, posts, truncated = fetch_posts(summary["id"])
            append_jsonl(
                OUTPUT,
                {
                    "topic_id": summary["id"],
                    "title": topic["title"],
                    "category": slug,
                    "tags": topic.get("tags", []),
                    "created_at": topic["created_at"],
                    "posts_count": topic["posts_count"],
                    "truncated": truncated,
                    "url": f"{BASE}/t/{topic['slug']}/{summary['id']}",
                    "posts": [
                        {
                            "post_id": post["id"],
                            "post_number": post["post_number"],
                            "username": post["username"],
                            "created_at": post["created_at"],
                            "reply_to": post.get("reply_to_post_number"),
                            "raw": post.get("raw", ""),
                        }
                        for post in posts
                    ],
                },
            )
            done.add(summary["id"])
            if index % 25 == 0:
                print(f"[{slug}] {index}/{len(topics)}", flush=True)
    print("완료", flush=True)


if __name__ == "__main__":
    main()
