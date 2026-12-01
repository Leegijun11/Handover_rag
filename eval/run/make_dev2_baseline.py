"""1차의 dev, final 실행 기록을 합쳐 dev2의 실행 기록을 만든다 (PROTOCOL_v2.md 변경 기록).

구성과 코드가 같으므로 다시 호출하지 않고 재사용한다. 같은 이름의 파일이 이미 있으면 덮어쓰지 않는다.

실행: python make_dev2_baseline.py
"""
import json

import config

CONFIGS = ("H3", "C1", "C2")  # 기준선 H3와 대조군
RUNS = (1, 2, 3)


def main() -> None:
    questions = config.load_questions("dev2")
    target = config.RUNS_DIR / "dev2"
    target.mkdir(parents=True, exist_ok=True)
    for name in CONFIGS:
        expected = {q["id"] for q in questions if name != "C2" or q["answerable"]}
        for run_number in RUNS:
            filename = f"{name}_run{run_number}.jsonl"
            output = target / filename
            if output.exists():
                raise SystemExit(f"이미 있습니다: {output}")
            lines = []
            for split in ("dev", "final"):
                lines += (config.RUNS_DIR / split / filename).read_text(encoding="utf-8").splitlines()
            ids = [json.loads(line)["id"] for line in lines]
            if len(ids) != len(set(ids)) or set(ids) != expected:
                raise SystemExit(f"{filename}: 문항이 맞지 않습니다 ({len(ids)}/{len(expected)})")
            output.write_text("\n".join(lines) + "\n", encoding="utf-8")
            print(f"{filename}: {len(lines)}문항")


if __name__ == "__main__":
    main()
