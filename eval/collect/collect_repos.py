"""문서·업데이트 수집: 공개 저장소 3개를 얕게(shallow) 복제한다.

- python/devguide        : 신규 기여자 가이드 (문서)
- python/peps            : Python 개선 제안서 (문서)
- python/steering-council: 운영위원회 월간 업데이트 (회의록 대용) + 운영 절차 문서
"""
import subprocess

from common import RAW_DIR

REPOS = ["python/devguide", "python/peps", "python/steering-council"]


def main() -> None:
    target_dir = RAW_DIR / "repos"
    target_dir.mkdir(parents=True, exist_ok=True)
    for repo in REPOS:
        destination = target_dir / repo.split("/")[1]
        if destination.exists():
            print(f"건너뜀(이미 있음): {destination}")
            continue
        print(f"복제: {repo}", flush=True)
        subprocess.run(
            ["git", "clone", "--depth", "1", f"https://github.com/{repo}.git", str(destination)],
            check=True,
        )


if __name__ == "__main__":
    main()
