"""test2 확인표를 만든다 (PROTOCOL_v2.md 3.1의 6번).

무작위 25개(시드 2026)의 질문, 참고 답안, 정답 근거 원문을 한 곳에 모은다. 두 번째 확인은 첫 번째에 뽑힌
질문을 빼고 다시 25개를 뽑는다. 한국어 번역은 확인을 돕는 용도이고 평가에는 영어 원문을 쓴다.

실행: python make_test2_review.py [회차]  ->  eval/data/review/test2_check_round<회차>.md (git에 올라가지 않는다)
"""
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
SEED, SIZE = 2026, 25

# id: (질문 번역, 참고 답안 번역)
KOREAN = {
    "t016": ("Python 3.12를 보안 수정 전용 상태로 바꾼 PR은 누가 올렸고, 그 PR이 인용한 일정 문서에서 3.12 릴리스 관리자는 누구인가?", "hugovk / Thomas Wouters"),
    "t041": ("2023년의 체크리스트 수정 PR에 따르면, 새 핵심 개발자는 어느 팀에서 빼야 하나?", "triage(분류) 팀"),
    "t065": ("2026년에 두 번째 타밀어 번역을 알린 사람에게 다른 사람들은 무엇을 권했나?", "공식 프로젝트로 보이지 않으니 조율 안내를 볼 것, 다른 타밀어 글타래의 팀과 함께할 것"),
    "t066": ("답글에 따르면 `del`은 왜 내장 함수 문서에 없나?", "함수가 아니라 문법 구문(문장)이기 때문"),
    "t083": ("여러 줄 문자열의 들여쓰기를 제거하는 제안은 누가 썼고, 대상 Python 버전은?", "Inada Naoki / 3.16"),
    "t014": ("베트남어 번역 정보를 추가한 PR은 누가 올렸고, 그 PR이 말하는 성숙도 기준을 정의한 제안은 누가 썼나?", "tamnd / Julien Palard, Inada Naoki, Victor Stinner"),
    "t029": ("2026년 7월의 한 PR이 NEWS 항목이 없을 때 봇이 연결하는 위치 표시(anchor)를 되살리며 다른 PR과 비슷하다고 했다. 그 다른 PR은 어떤 anchor를 되살렸고 언제 병합됐나?", "#backport-pr-title / 2026-07-11"),
    "t077": ("빌드 정보를 담는 정적 설명 파일 제안은 누가 썼고, 대상 Python 버전은?", "Filipe Laíns / 3.14"),
    "t080": ("PyModExport 확장 모듈 진입점 제안의 대상 버전과 작성자는?", "3.15 / Petr Viktorin"),
    "t072": ("한 작성자는 왜 more-itertools의 구현 대신 자기 nth_product를 만들었나?", "기존 구현은 원하는 순번까지 모든 조합을 하나씩 거쳐서 너무 느렸다"),
    "t054": ("2026년에 스타일 안내에 추가된 '타입 이름' 절은 어떤 표기를 선호하나?", "클래스 참조 또는 링크 없는 클래스 표기"),
    "t074": ("요약문이 모순된 unpacking 제안으로 파이썬 문법을 배우면 안 된다고 한 이유는?", "더 이상 관리하지 않는 과거 문서이므로 공식 문서를 읽어야 한다"),
    "t071": ("steve.dower는 파일 시스템 사용 안내를 어디에 넣자고 했나?", "튜토리얼"),
    "t063": ("최적화 빌드를 조금 고친 뒤 다시 빌드하는 글타래에서, gpshead에 따르면 부분 재빌드를 중시하지 않는 이유는? barry는 대신 어떻게 하나?", "PGO/LTO 빌드는 느린 릴리스 후보용 빌드이기 때문 / `make clean`부터 다시 빌드"),
    "t076": ("pyproject.toml의 의존성 그룹 제안은 누가 썼고, 상태는?", "Stephen Rosen / Final(확정)"),
    "t057": ("CLA 서명 사이트에 접속하지 못한 사람에게 어떤 대안이 제시됐고, 효과가 있었나?", "서식을 수동 제출 / 봇이 수동 제출을 인식하지 못해 효과 없었음"),
    "t031": ("badrisatyam1-ctrl의 코드 생성 도구 문서화 PR은 어떻게 됐나?", "병합되지 않고 닫힘 (2026-10-27)"),
    "t001": ("2023년 10월 초 운영위원회는 `yield from` 작업과 함께 두 제안을 논의했다. 둘 중 나중에 철회된 것은 무엇이고 누가 썼나?", "PEP 558 / Alyssa Coghlan"),
    "t079": ("SBOM(소프트웨어 구성 목록)으로 패키지를 파악하자는 제안은 누가 썼고, 상태는?", "Seth Larson / Final(확정)"),
    "t011": ("2024년에 python.org의 '기타 다운로드' 페이지에 플랫폼 제안을 언급해야 하는지 물은 사람은 누구이고, 그 제안의 후원자는 누구인가?", "rzehumat / Ned Deily"),
    "t015": ("2025년 1월에 지원 종료 브랜치의 릴리스 관리자 정책을 바꾼 PR은 누가 올렸고, 그 PR이 인용한 절차 문서는 누가 썼나?", "hugovk / Barry Warsaw, Guido van Rossum"),
    "t037": ("nedbat의 2025년 PR은 버전 상태 도표에 무엇을 추가했고, 어떻게 됐나?", "버그 수정 단계가 언제 보안 수정 단계로 바뀌는지 보여 주는 표시 / 병합되지 않고 닫힘"),
    "t013": ("2026년 2월 보안 대응팀 참여 안내 글은 누가 올렸고, 그 글이 말하는 팀 구성 제안의 후원자는 누구인가?", "sethmlarson / Gregory P. Smith"),
    "t058": ("중국어 문서 번역 오류 신고에서, 처음에 잘못 안내한 저장소와 올바른 저장소는?", "잘못: python-docs-zh-tw / 올바름: python-docs-zh-cn"),
    "t002": ("2023년 10월 핵심 개발자 스프린트를 돌아본 회의에서 어떤 제안의 승인 세부 사항도 확정했다. 그 제안의 작성자와 대상 버전은?", "Sam Gross / Python 3.13"),
}

# id: [(근거 ID, 원문에서 그대로 옮긴 문장, 번역)]  확인을 돕는 용도. 전체 원문은 아래에 접어 둔다.
KEY = {
    "t016": [("pr-1536", "Author: hugovk", "PR 작성자: hugovk"),
             ("doc-pep-0693-c01", "- 3.12 Release Manager: Thomas Wouters", "3.12 릴리스 관리자: Thomas Wouters")],
    "t041": [("pr-1191", "When adding new core devs, we can do some tidyup and remove them from the [triage team]",
              "새 핵심 개발자를 추가할 때, triage 팀에서 빼는 정리를 할 수 있다")],
    "t065": [("disc-106662-2", "This does not appear to be an official Python docs translation project.",
              "공식 Python 문서 번역 프로젝트로 보이지 않는다"),
             ("disc-106662-5", "I recommend you coordinate with @nammahari and the group from last week's post:",
              "지난주 글의 @nammahari 팀과 함께 조율하기를 권한다")],
    "t066": [("disc-64013-2", "`del` is not a function, it's a syntax construct", "`del`은 함수가 아니라 문법 구문이다")],
    "t083": [("doc-pep-0822-c01", "Author: Inada Naoki", "작성자: Inada Naoki"),
             ("doc-pep-0822-c01", "Python-Version: 3.16", "대상 버전: 3.16"),
             ("doc-pep-0822-c01", "This PEP proposes to add a feature that automatically removes indentation from",
              "여러 줄 문자열의 들여쓰기를 자동으로 없애는 기능을 제안한다")],
    "t014": [("pr-1789", "Author: tamnd", "PR 작성자: tamnd"),
             ("pr-1789", "Once the project reaches the maturity criteria defined in PEP 545,",
              "프로젝트가 PEP 545에 정의된 성숙도 기준에 도달하면"),
             ("doc-pep-0545-c01", "Author: Julien Palard <julien@palard.fr>,",
              "작성자: Julien Palard (전체 원문의 다음 줄에 Inada Naoki, Victor Stinner)")],
    "t029": [("pr-1856", "Similar to https://github.com/python/devguide/pull/1855.", "(질문에 나온 PR) #1855와 비슷하다"),
             ("pr-1855", "[PR #1855] Reinstate `#backport-pr-title` anchor", "PR #1855: `#backport-pr-title` anchor를 되살림"),
             ("pr-1855", "Status: merged", "상태: 병합됨"),
             ("pr-1855", "Closed: 2026-07-11", "병합(종료)일: 2026-07-11")],
    "t077": [("doc-pep-0739-c01", "Author: Filipe Laíns", "작성자: Filipe Laíns"),
             ("doc-pep-0739-c01", "Python-Version: 3.14", "대상 버전: 3.14")],
    "t080": [("doc-pep-0793-c01", "Author: Petr Viktorin", "작성자: Petr Viktorin"),
             ("doc-pep-0793-c01", "Python-Version: 3.15", "대상 버전: 3.15")],
    "t072": [("disc-37147-3", "it is based on `islice` which iterates through every combination until the index enumerator matches.",
              "기존 구현은 원하는 순번이 나올 때까지 모든 조합을 하나씩 거친다"),
             ("disc-37147-3", "because it was too slow.", "너무 느려서 직접 만들었다")],
    "t054": [("pr-1828", "Class references or unlinked class styling are preferred,", "클래스 참조 또는 링크 없는 클래스 표기를 선호한다")],
    "t074": [("disc-40657-2", "PEP 448 is, at this point, a historical document that you should not be using to learn about Python syntax.",
              "PEP 448은 이제 과거 문서라서 Python 문법을 배우는 데 쓰면 안 된다"),
             ("disc-40657-2", "PEPs are not further maintained once accepted and implemented. You should read the Python documentation instead.",
              "승인·구현된 PEP는 더 관리하지 않는다. 대신 Python 문서를 읽어야 한다")],
    "t071": [("disc-107966-4", "Add it into the tutorial?", "튜토리얼에 넣으면 어떨까?")],
    "t063": [("disc-105001-3", "they are only intended to be used for slow release-candidate style builds.",
              "(PGO/LTO 빌드는) 느린 릴리스 후보용 빌드에만 쓰려는 것이다"),
             ("disc-105001-5", "I just build from `make clean` too.", "나도 그냥 `make clean`부터 빌드한다")],
    "t076": [("doc-pep-0735-c01", "Author: Stephen Rosen", "작성자: Stephen Rosen"),
             ("doc-pep-0735-c01", "Status: Final", "상태: Final")],
    "t057": [("disc-50325-3", "It can be submitted manually", "수동으로 제출할 수 있다"),
             ("disc-50325-5", "No, CPython's bots do not recognize manual submissions!",
              "아니다, CPython의 봇은 수동 제출을 인식하지 않는다")],
    "t031": [("pr-1943", "Status: closed", "상태: closed (병합되지 않고 닫힘. 병합된 것은 merged로 표시)"),
             ("pr-1943", "Closed: 2026-10-27", "닫힌 날: 2026-10-27")],
    "t001": [("minutes-2023-10-02", "as well as PEPs [667](https://peps.python.org/pep-0667/)/[558](https://peps.python.org/pep-0558/).",
              "(회의록) PEP 667과 558도 논의했다"),
             ("doc-pep-0558-c01", "Status: Withdrawn", "PEP 558의 상태: 철회"),
             ("doc-pep-0558-c01", "Author: Alyssa Coghlan", "작성자: Alyssa Coghlan")],
    "t079": [("doc-pep-0770-c01", "Author: Seth Larson", "작성자: Seth Larson"),
             ("doc-pep-0770-c01", "Status: Final", "상태: Final")],
    "t011": [("disc-60539-1", "Post 1 by rzehumat on 2024-08-11", "글 작성자: rzehumat"),
             ("disc-60539-1", "I was wondering if PEP 730 should be mentioned there", "PEP 730을 거기에 언급해야 하는지 궁금하다"),
             ("doc-pep-0730-c01", "Sponsor: Ned Deily", "PEP 730의 후원자: Ned Deily")],
    "t015": [("pr-1483", "Author: hugovk", "PR 작성자: hugovk"),
             ("pr-1483", "As detailed in [PEP 101]", "PEP 101에 설명된 대로"),
             ("doc-pep-0101-c01", "Author: Barry Warsaw <barry@python.org>, Guido van Rossum",
              "PEP 101의 작성자: Barry Warsaw, Guido van Rossum")],
    "t037": [("pr-1529", "This adds a yellow security tail to the green bugfix bars:", "초록색 버그 수정 막대에 노란색 보안 꼬리를 추가한다"),
             ("pr-1529", "Status: closed", "상태: closed (병합되지 않고 닫힘)")],
    "t013": [("disc-106253-1", "Post 1 by sethmlarson on 2026-02-23", "글 작성자: sethmlarson"),
             ("disc-106253-1", "described in [PEP 811]", "PEP 811에 설명된"),
             ("doc-pep-0811-c01", "Sponsor: Gregory P. Smith", "PEP 811의 후원자: Gregory P. Smith")],
    "t058": [("disc-63922-2", "https://github.com/python/python-docs-zh-tw?", "처음 안내한 저장소: python-docs-zh-tw"),
             ("disc-63922-4", "Sorry, I gave the wrong URL just now. The repository for the Simplified Chinese translation is at https://github.com/python/python-docs-zh-cn",
              "방금 주소를 잘못 알려 드렸다. 간체 중국어 번역 저장소는 python-docs-zh-cn이다")],
    "t002": [("minutes-2023-10-23", "recapped the recent Core Developer Sprint.", "(회의록) 최근 핵심 개발자 스프린트를 돌아봤다"),
             ("minutes-2023-10-23", "The SC discussed the final specifics for accepting", "(회의록) 승인의 마지막 세부 사항을 논의했다"),
             ("minutes-2023-10-23", "[PEP 703 (Making the Global Interpreter Lock Optional in CPython)]", "(그 대상) PEP 703"),
             ("doc-pep-0703-c01", "Author: Sam Gross", "작성자: Sam Gross"),
             ("doc-pep-0703-c01", "Python-Version: 3.13", "대상 버전: 3.13")],
}


def main() -> None:
    round_number = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    records = {r["evidence_id"]: r for r in
               map(json.loads, (DATA / "records" / "records.jsonl").read_text(encoding="utf-8").splitlines())}
    pool = [json.loads(l) for l in (HERE / "test2.jsonl").read_text(encoding="utf-8").splitlines()]
    for _ in range(round_number):
        picked = random.Random(SEED).sample(pool, SIZE)
        pool = [q for q in pool if q not in picked]

    for question in picked:  # 뽑아 둔 문장은 원문에 그대로 있어야 한다
        for evidence_id, quote, _ in KEY.get(question["id"], []):
            if evidence_id not in question["gold_evidence"] or quote not in records[evidence_id]["text"]:
                raise SystemExit(f"{question['id']}: 근거 문장이 원문에 없음 ({evidence_id}: {quote[:50]})")

    lines = [f"# test2 확인표 {round_number}회차 ({len(picked)}개, 시드 {SEED})", "",
             "항목마다 세 가지를 확인해 주세요.",
             "1. 참고 답안이 원문과 맞는가",
             "2. 정답 근거(원문)만으로 답할 수 있는가. 두 번 찾는 문제(multi)는 **자료 하나만으로는** 답할 수 없어야 합니다",
             "3. 질문의 뜻이 하나로 읽히는가", "",
             "**근거 문장**(AI가 원문에서 뽑아 번역한 것)을 보고 판단하고, 이상하면 그 아래 **전체 원문**을 펼치세요.",
             "미리보기(Ctrl+Shift+V)로 보면 전체 원문이 접혀 있습니다.", ""]
    for number, q in enumerate(picked, 1):
        korean = KOREAN.get(q["id"])
        lines += ["---", "", f"## {number}. {q['id']} · {q['type']}", "", f"**질문**: {q['question']}", ""]
        if korean:
            lines += [f"> 번역: {korean[0]}", ""]
        lines += [f"**참고 답안**: {q['reference_answer']}", ""]
        if korean:
            lines += [f"> 번역: {korean[1]}", ""]
        if not q["answerable"]:
            lines += ["답 없는 질문입니다. `eval/data/records/records.jsonl`에서 핵심 단어를 검색해 답이 없는지 확인하세요.", ""]
        for evidence_id in q["gold_evidence"]:
            quotes = [(quote, meaning) for source, quote, meaning in KEY.get(q["id"], []) if source == evidence_id]
            if quotes:
                lines += [f"**근거 문장** · `{evidence_id}`", ""]
                for quote, meaning in quotes:
                    lines += [f"- 원문: ``{quote}``", f"  - 번역: {meaning}"]
                lines.append("")
        for evidence_id in q["gold_evidence"]:
            record = records[evidence_id]
            lines += [f"<details><summary>전체 원문 {evidence_id}</summary>", "", record["meta"]["url"], "",
                      "````text", record["text"], "````", "", "</details>", ""]
        lines += ["**확인 결과**: [ ] 맞음  [ ] 답안 틀림  [ ] 근거 틀림  [ ] 질문 모호", ""]

    output = DATA / "review" / f"test2_check_round{round_number}.md"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines), encoding="utf-8")
    untranslated = [q["id"] for q in picked if q["id"] not in KOREAN]
    print(f"{len(picked)}개 -> {output}")
    print("번역 없는 항목:", untranslated)


if __name__ == "__main__":
    main()
