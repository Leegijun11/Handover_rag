"""수집 스크립트 공통 도구 (표준 라이브러리만 사용).

원칙: 공개 자료만, 낮은 속도로, 원본은 eval/data/ 아래에만 저장한다 (git 제외).
"""
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = EVAL_DIR / "data" / "raw"
USER_AGENT = "handover-rag-eval-collector/0.1 (research, low request rate)"


def get_json(url: str, headers: dict | None = None, delay: float = 1.0, retries: int = 5):
    """GET -> JSON. 429/5xx는 대기 후 재시도. 요청 후 delay초 쉰다."""
    request_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    request_headers.update(headers or {})
    for attempt in range(retries):
        try:
            request = urllib.request.Request(url, headers=request_headers)
            with urllib.request.urlopen(request, timeout=60) as response:
                data = json.loads(response.read().decode("utf-8"))
            time.sleep(delay)
            return data
        except urllib.error.HTTPError as error:
            if error.code in (429, 500, 502, 503, 504):
                wait = int(error.headers.get("Retry-After", 0)) or 10 * (attempt + 1)
                print(f"  HTTP {error.code}, {wait}s 대기 후 재시도: {url}", flush=True)
                time.sleep(wait)
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as error:
            print(f"  네트워크 오류({error}), 재시도: {url}", flush=True)
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"요청 실패: {url}")


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def append_jsonl(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(row, ensure_ascii=False) + "\n")
