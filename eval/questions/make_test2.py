"""2차 시험 문제(test2)를 만든다 (PROTOCOL_v2.md 3.1).

원칙
- 질문은 실제 레코드를 읽고 AI(Claude)가 작성했다. 작성자는 1차의 실패 원인과 개선 계획을 알고 있다.
- 개선 설계(PROTOCOL_v2.md 4장)를 확정한 뒤, 개선 코드를 만들기 전에 작성했다. 챗봇이나 의미 검색에는 넣지 않았고
  원문 읽기와 키워드 검색만 썼다.
- 1차의 질문(dev, final, 실제 질문)에서 정답 근거로 쓴 레코드는 쓰지 않는다.
- 정답 근거는 2023-10 이후 자료다. 두 번 찾는 질문(multi)만 근거 중 하나 이상이 이후면 허용한다.
- 목록형의 정답 근거는 제목 조건으로 계산한다.

실행: python make_test2.py  ->  eval/questions/test2.jsonl, 규칙 검사 결과 출력
"""
import json
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECORDS = HERE.parent / "data" / "records" / "records.jsonl"
OUTPUT = HERE / "test2.jsonl"
CUT = "2023-10"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

records = {r["evidence_id"]: r for r in map(json.loads, RECORDS.read_text(encoding="utf-8").splitlines())}


def pep(number: int, chunk: int = 1) -> str:
    return f"doc-pep-{number:04d}-c{chunk:02d}"


def pr_titles(pattern: str) -> list[str]:
    """2023-10 이후에 연 PR 중 제목(첫 줄)이 패턴에 맞는 것."""
    return sorted(
        i for i, r in records.items()
        if r["source"] == "pr" and r["meta"]["created_at"][:7] >= CUT
        and re.search(pattern, r["meta"]["title"], re.I)
    )


MINUTES_1002 = "minutes-2023-10-02"
MINUTES_1016 = "minutes-2023-10-16"
MINUTES_1023 = "minutes-2023-10-23"
MINUTES_1030 = "minutes-2023-10-30"
MINUTES_LATE23 = "minutes-2023-11-12-november-december-2023-steering-council-c0"
MINUTES_Q1 = "minutes-2024-01-02-03-january-through-march-2024-sc-update-c0"
MINUTES_Q2 = "minutes-2024-04-05-06-april-through-june-19-2024-steering-coun-c0"
MINUTES_1009 = "minutes-2024-10-09"

# (type, question, gold_evidence, reference_answer)
QUESTIONS = [
    # ---------------- 두 번 찾아야 하는 질문 30 ----------------
    ("multi", "In early October 2023 the Steering Council discussed two proposals alongside the ongoing `yield from` work in generators. Which of the two was later withdrawn, and who wrote it?",
     [MINUTES_1002, pep(558)], "PEP 558, written by Alyssa Coghlan"),
    ("multi", "At the meeting where the Steering Council recapped the October 2023 Core Developer Sprint, it also finalized acceptance details for a proposal. Who wrote that proposal and which Python version does it target?",
     [MINUTES_1023, pep(703)], "Sam Gross; Python 3.13 (PEP 703)"),
    ("multi", "In late October 2023, which existing policy did the Steering Council say should apply to a requested breaking change in a Tkinter method, and who authored that policy?",
     [MINUTES_1030, pep(387)], "The backwards compatibility policy (PEP 387), authored by Benjamin Peterson"),
    ("multi", "In the late-2023 Steering Council update, where did the council announce its feeling about a dataclass-related proposal that needed more consensus, and what eventually happened to that proposal?",
     [MINUTES_LATE23 + "1", pep(712)], "On discuss.python.org; the proposal (PEP 712) was rejected"),
    ("multi", "Whose employer changes led the Steering Council to check a governance rule in spring 2024, and at most how many council members may work for the same employer under it?",
     [MINUTES_Q2 + "4", pep(13, 7)], "Greg and Barry; at most 2 (PEP 13, conflicts of interest)"),
    ("multi", "Who started the October 2023 thread asking to document the `__signature__` attribute, and which authors wrote the proposal that the post cites?",
     ["disc-35931-1", pep(362)], "Gouvernathor; Brett Cannon, Jiwon Seo, Yury Selivanov and Larry Hastings (PEP 362)"),
    ("multi", "Who complained in 2025 that the venv documentation's wording 'may optionally be isolated' is misleading, and who wrote the proposal they quoted against it?",
     ["disc-98859-1", pep(405)], "dek0n; Carl Meyer (PEP 405)"),
    ("multi", "A 2025 poster found links to historical proposals annoying and used TypedDict as the example. Who wrote the second of the two proposals the poster cited?",
     ["disc-80810-1", pep(655)], "David Foster (PEP 655)"),
    ("multi", "In November 2024 a poster shared a pull request re-creating documentation pages for removed modules. Which two modules did it show, and who wrote the removal proposal the poster planned to cover next?",
     ["disc-70652-1", pep(594)], "cgi and cgitb; Christian Heimes and Brett Cannon (PEP 594)"),
    ("multi", "Who asked in August 2025 about edge cases in the line numbers reported by `co_lines`, and who wrote the proposal that the post says introduced it?",
     ["disc-103289-1", pep(626)], "alwaysmpe; Mark Shannon (PEP 626)"),
    ("multi", "Who asked in 2024 whether python.org's 'other downloads' page should mention a platform proposal, and who sponsored that proposal?",
     ["disc-60539-1", pep(730)], "rzehumat; Ned Deily (PEP 730, iOS support)"),
    ("multi", "An October 2026 thread suggested documenting why the `operator` module omits short-circuit operators, following a discussion of a language proposal. Who wrote that proposal and what is its status?",
     ["disc-109516-1", pep(824)], "Marc Mueller; Draft (PEP 824)"),
    ("multi", "Who posted the February 2026 invitation to join the Python Security Response Team, and who sponsored the proposal it refers to for the team's membership?",
     ["disc-106253-1", pep(811)], "sethmlarson; Gregory P. Smith (PEP 811)"),
    ("multi", "Who opened the pull request adding Vietnamese translation details, and who wrote the proposal defining the maturity criteria it refers to?",
     ["pr-1789", pep(545)], "tamnd; Julien Palard, Inada Naoki and Victor Stinner (PEP 545)"),
    ("multi", "Who opened the January 2025 pull request updating the release manager policy for end-of-life branches, and who authored the process document it quotes?",
     ["pr-1483", pep(101)], "hugovk; Barry Warsaw and Guido van Rossum (PEP 101)"),
    ("multi", "Who opened the pull request that moved Python 3.12 to security-only status, and who is named as the 3.12 release manager in the schedule it cites?",
     ["pr-1536", pep(693)], "hugovk; Thomas Wouters (PEP 693)"),
    ("multi", "The pull request that added zizmor to pre-commit followed an earlier CI change. What did that earlier change declare, and who wrote it?",
     ["pr-1812", "pr-1811"], "Workflow-level `permissions: {}` pinning the GITHUB_TOKEN to read access; arpitjain099"),
    ("multi", "A pull request fixed the missing chart of unsupported versions. Which earlier pull request had caused the problem, and who wrote that earlier one?",
     ["pr-1776", "pr-1708"], "PR #1708 (Make release cycle charts reusable) by hugovk"),
    ("multi", "The pull request that made the main branch version substitute automatically came from a suggestion on an earlier pull request. What happened to that earlier pull request?",
     ["pr-1583", "pr-1582"], "PR #1582 (Python 3.15 is now main) was closed without being merged"),
    ("multi", "The pull request removing outdated yum instructions was described as similar to another one. What did that other pull request add, and when was it merged?",
     ["pr-1318", "pr-1317"], "macOS tabs for Homebrew/MacPorts and for different Python versions; merged 2024-05-09 (PR #1317)"),
    ("multi", "The pull request that activates tabs based on the visitor's operating system built on two earlier pull requests. Who wrote them, and which new dependency did the first one introduce?",
     ["pr-1216", "pr-1205", "pr-1206"], "lancegoyke wrote both; the first introduced sphinx-inline-tabs"),
    ("multi", "The pull request that restored building with Python 3.10 points to two earlier pull requests. For the lower-numbered one, who wrote it and which deprecated call did it replace?",
     ["pr-1436", "pr-1097"], "hugovk; it replaced datetime.utcnow() with now(UTC)"),
    ("multi", "How long was the Argument Clinic page before it was split into separate tutorial and how-to pages in 2025, and when was the first earlier pull request mentioned there merged?",
     ["pr-1641", "pr-1160"], "About 2250 lines; PR #1160 was merged 2023-09-26"),
    ("multi", "The pull request removing the `serve` target from make.bat noted that another target was missing on Windows. Who wrote the pull request that introduced that target under its former name?",
     ["pr-1365", "pr-1208"], "hugovk (PR #1208 added `make autobuild`, later renamed htmllive)"),
    ("multi", "A pull request made tab titles consistent as a follow-on to an earlier one. Who wrote the earlier pull request, and which sections of the setup page did it change?",
     ["pr-1634", "pr-1632"], "brettcannon; the WASI and container sections"),
    ("multi", "Why did the pull request switching the macOS instructions to `make -j8` consider the previous command a problem, and who wrote the pull request it followed on from?",
     ["pr-1545", "pr-1541"], "`$(nproc)` can fail on macOS without coreutils; AA-Turner (PR #1541)"),
    ("multi", "A follow-up pull request disabled analytics only for preview builds. Where does it say the guide is hosted, and why did the author of the original pull request want analytics?",
     ["pr-1751", "pr-1749"], "On Read the Docs; to see what people read and do not read, especially to help plan the future contribution guide"),
    ("multi", "Whose language did the pull request renaming `core-developers/` to `core-team/` say it was following, and when was the earlier Setup and Building restructuring it points to merged?",
     ["pr-1593", "pr-1467"], "The language of PEP 13 (language governance); merged 2025-03-23"),
    ("multi", "A July 2026 pull request restored an anchor that Bedevere links to when a NEWS entry is missing, and called itself similar to another one. Which anchor did that other pull request restore, and when was it merged?",
     ["pr-1856", "pr-1855"], "The #backport-pr-title anchor; merged 2026-07-11"),
    ("multi", "A 2024 pull request removed a leftover `make serve` stub, citing similar changes in other repositories. Which repositories were those, and what command had replaced `make serve` in the earlier change?",
     ["pr-1362", "pr-826"], "The CPython and PEPs repositories; `make serve` had been replaced with `make htmlview`"),

    # ---------------- PR 상태·내용 25 (병합 없이 닫힌 것 10) ----------------
    ("pr_fact", "What happened to badrisatyam1-ctrl's pull request documenting CPython's code generation tools?",
     ["pr-1943"], "It was closed without being merged (2026-10-27)"),
    ("pr_fact", "Was the proposal to add Pixi setup instructions for macOS accepted?",
     ["pr-1931"], "No, it was closed without being merged on 2026-10-23"),
    ("pr_content", "Why did a 2026 pull request propose guidelines on bulk reporting of issues, and was it merged?",
     ["pr-1905"], "A user had opened more than 45 issues in an hour from LLM analysis; it was closed without being merged"),
    ("pr_fact", "Did the pull request that proposed documenting Gmail filters for GitHub notifications get merged?",
     ["pr-1756"], "No, it was closed without being merged (2026-03-04)"),
    ("pr_content", "After analytics showed many readers landing on the `contrib/` pages, what did a pull request suggest, and what was the result?",
     ["pr-1753"], "To stop building those pages; the pull request was closed without being merged"),
    ("pr_content", "Why did a contributor want the guide to stop suggesting `make -j`, and did that pull request get merged?",
     ["pr-1543"], "`make -j` puts no limit on concurrent jobs, so builds with LTO can easily run out of memory; it was closed without being merged"),
    ("pr_content", "What did nedbat's 2025 pull request add to the Python version status chart, and what happened to it?",
     ["pr-1529"], "A security tail on the bugfix bars showing when bugfix releases become security releases; closed without being merged"),
    ("pr_fact", "When was the pull request adding beta release dates to the release JSON closed, and was it merged?",
     ["pr-1554"], "Closed on 2025-11-10 without being merged"),
    ("pr_fact", "Did the project accept the change removing the suggestion that CPython could be cloned over HTTPS?",
     ["pr-1287"], "No, the pull request was closed without being merged (2024-03-08)"),
    ("pr_fact", "What was the outcome of SilverRainZ's pull request about literal formatting for extlinks and removing a custom extension?",
     ["pr-1298"], "Closed without being merged on 2024-07-16"),
    ("pr_content", "According to a 2023 pull request updating a checklist, which team should new core developers be removed from?",
     ["pr-1191"], "The triage team"),
    ("pr_content", "How much did adding `-j auto` to the Makefile reduce the developer guide's build time?",
     ["pr-1220"], "From 2.9s to 1.4s, about twice as fast (on a 16-core CPU)"),
    ("pr_content", "What two things did encukou's early-2024 pull request about platforms document, and was it merged?",
     ["pr-1281"], "The OS-Unsupported label and the Platforms experts list; merged 2024-02-29"),
    ("pr_fact", "Who added the section on getting a python.org email address for core team members, and when was it merged?",
     ["pr-1495"], "Emir2099; merged 2025-01-22"),
    ("pr_content", "Which entries were moved into the new Security section of the developer guide in 2026, and who made the change?",
     ["pr-1805"], "The Python Security Response Team and Software Bill-of-Materials entries; hugovk"),
    ("pr_content", "According to the pull request adding a note on unexpected exceptions to the security policy, when does such an exception count as a security issue?",
     ["pr-1825"], "Only if it can be triggered by an attacker and causes actual availability harm"),
    ("pr_content", "What did serhiy-storchaka's pull request document about attribute setters generated by Argument Clinic?",
     ["pr-1886"], "Handling attribute deletion: the setter rejects it by default, and the @deleter directive lets the implementation handle it"),
    ("pr_content", "What changed in the Python Security Response Team's inactivity policy in September 2026?",
     ["pr-1911"], "Member activity is reviewed biannually, and former release managers and team admins are included in the check"),
    ("pr_content", "What did a pull request correct about where `xcode-select --install` puts headers on current macOS?",
     ["pr-1936"], "It does not install headers into /usr/include; they are in the SDK reported by `xcrun --show-sdk-path`"),
    ("pr_fact", "Was the packaging council's repository added to the developer guide, and when?",
     ["pr-1909"], "Yes, the pull request was merged on 2026-10-17"),
    ("pr_fact", "When was the PowerShell command for checking out other people's pull requests merged into the Git bootcamp?",
     ["pr-1666"], "2026-05-07"),
    ("pr_content", "What line-ending problem did Emma Smith notice when adding herself to the core developers file?",
     ["pr-1622"], "The CSV file uses CR line endings, and the editor changed another person's entry to end in CR instead of LF"),
    ("pr_content", "How long had the issue behind adding 'boolean' to the style guide been open, and how much support did it have?",
     ["pr-1636"], "11 months, with 10 votes in favour of the Google guidance and none against"),
    ("pr_content", "What styling does the 'type names' section added to the style guide in 2026 prefer for type names?",
     ["pr-1828"], "Class references or unlinked class styling"),
    ("pr_content", "What did a mid-2026 pull request do with the 'GitHub issues for BPO users' page, and why?",
     ["pr-1850"], "Dispersed it: several points were already covered in the issue tracker page and others were generally useful, so they were moved there"),

    # ---------------- 이어지는 대화 10 ----------------
    ("discussion_thread", "In the discussion about replacing the CPython command line options -d and -v with -X options, what transition did pitrou propose, and what name had vstinner chosen for -d in PyConfig?",
     ["disc-46726-4", "disc-46726-5"], "Add -X aliases, later deprecate and remove -d and -v; the PyConfig name is parser_debug"),
    ("discussion_thread", "Someone could not reach the site for signing the CLA. What alternative was suggested, and did it work?",
     ["disc-50325-3", "disc-50325-5"], "Submitting the contributor form manually; it did not work because CPython's bots do not recognize manual submissions"),
    ("discussion_thread", "In a report about a mistranslation in the Chinese documentation, which repository was first suggested by mistake and which one is correct?",
     ["disc-63922-2", "disc-63922-4"], "python-docs-zh-tw was suggested by mistake; the Simplified Chinese repository is python-docs-zh-cn"),
    ("discussion_thread", "What was wrong with the os.kill() documentation according to a forum report, and which CPython issue number was opened for it?",
     ["disc-67031-1", "disc-67031-3"], "It says the Windows version accepts process handles, which it does not; issue 125298"),
    ("discussion_thread", "In the discussion on adopting GitHub issue types, what reasons did AA-Turner and brettcannon give for not preferring them over labels?",
     ["disc-79440-2", "disc-79440-4"], "Custom labels are more granular than bug/feature types; types would only help for labels wanted solely on issues, since types do not work on pull requests"),
    ("discussion_thread", "Who reported the stray leading whitespace in Sphinx build output to the Sphinx project, and was that contribution merged?",
     ["disc-53308-3", "disc-53308-4"], "methane reported it; the contribution was merged"),
    ("discussion_thread", "A user wanted the z/OS entry on the Python download page updated. Where were they advised to raise it, and was the page eventually updated?",
     ["disc-59726-2", "disc-59726-5"], "In the pythondotorg issue tracker; yes, the page was updated"),
    ("discussion_thread", "In the thread about rebuilding optimized CPython after small changes, why is incremental rebuilding not a focus according to gpshead, and what does barry do instead?",
     ["disc-105001-3", "disc-105001-5"], "PGO/LTO builds are meant for slow release-candidate style builds; barry rebuilds from `make clean`"),
    ("discussion_thread", "Why was the monthly free-threading documentation meeting discontinued, and which meeting were people welcomed to instead?",
     ["disc-106565-1", "disc-106565-2"], "The organizer was leaving Quansight; the monthly documentation community meeting (first Tuesday)"),
    ("discussion_thread", "What did others advise the person who announced a second Tamil translation effort in 2026?",
     ["disc-106662-2", "disc-106662-5"], "It did not appear to be an official project (see the coordination guide), and to coordinate with the group already working in the other Tamil thread"),

    # ---------------- 대화 글 하나 10 ----------------
    ("discussion", "Why is `del` not listed in the built-in functions documentation, according to the reply to that question?",
     ["disc-64013-2"], "It is not a function but a syntax construct (a statement)"),
    ("discussion", "Why does Python 3.13 use Unicode 15.1.0 rather than 16.0.0?",
     ["disc-73989-3"], "Unicode 16.0.0 was released too close to the final release, after betas and release candidates were already out"),
    ("discussion", "In a thread about automated documentation checks, which link checking tool did someone say Jupyter maintains?",
     ["disc-35137-5"], "pytest-check-links"),
    ("discussion", "What did storchaka say had long prevented running the Python tests with -Werror?",
     ["disc-75234-4"], "Deprecation warnings from third-party code, usually vendored in pip"),
    ("discussion", "Where did nedbat think the asyncio function reference should send readers about keeping a reference to a task?",
     ["disc-107045-3"], "To the conceptual overview of tasks, with only a one-line note in the reference"),
    ("discussion", "Where did steve.dower suggest putting a guide on filesystem interactions?",
     ["disc-107966-4"], "In the tutorial"),
    ("discussion", "Why did a poster write their own nth_product instead of relying on the more-itertools version?",
     ["disc-37147-3"], "The existing version iterates through every combination up to the index, which was too slow"),
    ("discussion", "What did DavidCEllis say should at least be documented about descriptor-typed fields in dataclasses?",
     ["disc-91948-3"], "That they do not work with slotted classes"),
    ("discussion", "Why did a reply say the unpacking proposal with a contradictory abstract should not be used to learn Python syntax?",
     ["disc-40657-2"], "It is a historical document that is no longer maintained; the Python documentation should be read instead"),
    ("discussion", "Why did ncoghlan expect GitHub issue types to be a poor fit for the python organization?",
     ["disc-79440-5"], "The setting is organization-wide, while the organization hosts many different kinds of projects"),

    # ---------------- 설계 제안서 정보 10 ----------------
    ("pep_meta", "Who wrote the proposal for dependency groups in pyproject.toml, and what is its status?",
     [pep(735)], "Stephen Rosen; Final"),
    ("pep_meta", "Who authored the proposal for a static build-details description file, and which Python version does it target?",
     [pep(739)], "Filipe Laíns; Python 3.14"),
    ("pep_meta", "What happened to the proposal to disallow bare except clauses, and who wrote it?",
     [pep(760)], "Withdrawn; Pablo Galindo Salgado and Brett Cannon"),
    ("pep_meta", "Who wrote the proposal on measuring Python packages with Software Bill-of-Materials data, and what is its status?",
     [pep(770)], "Seth Larson; Final"),
    ("pep_meta", "Which Python version does the PyModExport extension module entry point proposal target, and who wrote it?",
     [pep(793)], "Python 3.15; Petr Viktorin"),
    ("pep_meta", "What was the outcome of the shared object proxies proposal, and who wrote it?",
     [pep(797)], "Rejected; Peter Bierma"),
    ("pep_meta", "Who are the authors of the pretty print protocol proposal, and what is its status?",
     [pep(813)], "Barry Warsaw and Eric V. Smith; Draft"),
    ("pep_meta", "Who wrote the dedented multiline string proposal, and which Python version does it target?",
     [pep(822)], "Inada Naoki; Python 3.16"),
    ("pep_meta", "What is the status of the proposal on a path to a supported JIT compiler for CPython, and who wrote it?",
     [pep(836)], "Withdrawn; Savannah Ostrowski, Ken Jin and Brandt Bucher"),
    ("pep_meta", "Who wrote the proposal for a generational incremental garbage collector, and which Python version does it target?",
     [pep(848)], "Mark Shannon; Python 3.16"),

    # ---------------- 회의록 5 ----------------
    ("minutes", "Which memory sharing project did the Developer in Residence report helping with in mid-October 2023, and whom was he helping?",
     [MINUTES_1016], "MemHive, helping Yury"),
    ("minutes", "In the late-2023 Steering Council update, what PyPI-related policy did the council say needed to be drafted?",
     [MINUTES_LATE23 + "2"], "An official policy around the 'python' and 'cpython' organizations on PyPI"),
    ("minutes", "In early 2024, what did the Steering Council say had to be shown before required code reviews could cover all pull requests?",
     [MINUTES_Q1 + "3"], "That it can work on a smaller, uncontroversial scale first (new-feature pull requests)"),
    ("minutes", "Which voting method was discussed for the upcoming Steering Council election in October 2024, and how much time did the Python Software Foundation need to implement new voting tools?",
     [MINUTES_1009], "STAR voting; four weeks"),
    ("minutes", "In the spring 2024 update, what happened after the first Communications Liaison offer fell through?",
     [MINUTES_Q2 + "2"], "An offer was extended to the equally qualified alternate candidate"),

    # ---------------- 목록 5 (정답 근거는 제목 조건으로 계산) ----------------
    ("list", "Which pull requests opened since October 2023 mention WASI in their title?",
     pr_titles(r"\bWASI\b"), "All such pull requests (computed from titles)"),
    ("list", "Which pull requests opened since October 2023 mention linkcheck in their title?",
     pr_titles(r"\blinkcheck\b"), "All such pull requests (computed from titles)"),
    ("list", "Which pull requests opened since October 2023 bumped the sphinx-lint version?",
     pr_titles(r"^Bump sphinx-lint from"), "All such pull requests (computed from titles)"),
    ("list", "Which pull requests opened since October 2023 mention AI in their title?",
     pr_titles(r"\bAI\b"), "All such pull requests (computed from titles)"),
    ("list", "Which pull requests opened since October 2023 mention Plausible in their title?",
     pr_titles(r"\bPlausible\b"), "All such pull requests (computed from titles)"),

    # ---------------- 답 없음 10 ----------------
    ("unanswerable", "How much does it cost per month to host the developer guide on Read the Docs?", [], "Not in the corpus"),
    ("unanswerable", "How many downloads did the Vietnamese documentation translation receive in 2026?", [], "Not in the corpus"),
    ("unanswerable", "What nightly hotel room rate was agreed for the core developer sprint in Cambridge?", [], "Not in the corpus (only hotel bookings are mentioned)"),
    ("unanswerable", "What phone number should be used to report a vulnerability to the Python Security Response Team?", [], "Not in the corpus"),
    ("unanswerable", "Which discount code were core developers given to register for PyCon US 2025?", [], "Not in the corpus"),
    ("unanswerable", "How long does the full CPython test suite take to run on the s390x buildbot?", [], "Not in the corpus"),
    ("unanswerable", "What reason did reviewers give for closing the pull request that added Pixi setup instructions?", [], "Not in the corpus (review comments were not collected)"),
    ("unanswerable", "Who approved the pull request that added the packaging council repository?", [], "Not in the corpus (reviews were not collected)"),
    ("unanswerable", "How many page views did the developer guide receive in its first month after analytics were added in 2026?", [], "Not in the corpus"),
    ("unanswerable", "How many members does the documentation community's Discord server have?", [], "Not in the corpus"),
]

QUOTA = {"multi": 30, "pr": 25, "discussion_thread": 10, "list": 5, "discussion": 10, "pep_meta": 10,
         "minutes": 5, "unanswerable": 10}


def month_of(evidence_id: str) -> str:
    """자료가 만들어진 YYYY-MM. 알 수 없으면 빈 문자열."""
    record = records[evidence_id]
    if record["source"] in ("pr", "discussion"):
        return record["meta"]["created_at"][:7]
    if record["source"] == "minutes":
        match = re.match(r"minutes-(\d{4})-(\d{2})", evidence_id)
        return f"{match.group(1)}-{match.group(2)}" if match else ""
    first = re.sub(r"-c\d+$", "-c01", evidence_id)
    match = re.search(r"^Created:\s*(\d{1,2})[- ]([A-Za-z]{3})\w*[- ](\d{4})", records[first]["text"], re.M)
    return f"{match.group(3)}-{MONTHS.index(match.group(2).title()) + 1:02d}" if match else ""


def first_round_gold() -> set[str]:
    used = set()
    for name in ("questions.jsonl", "unseen.jsonl", "unseen2.jsonl"):
        for line in (HERE / name).read_text(encoding="utf-8").splitlines():
            used |= set(json.loads(line)["gold_evidence"])
    return used


def main() -> None:
    used, problems, rows = first_round_gold(), [], []
    for number, (kind, question, gold, reference) in enumerate(QUESTIONS, 1):
        name = f"t{number:03d}"
        missing = [g for g in gold if g not in records]
        if missing:
            problems.append(f"{name} 정답 근거 없음: {missing}")
            continue
        if (kind == "unanswerable") != (not gold):
            problems.append(f"{name} 답 없음 표시와 근거가 맞지 않음")
        if reused := sorted(set(gold) & used):
            problems.append(f"{name} 1차에서 쓴 근거: {reused}")
        months = [month_of(g) for g in gold]
        recent = [m >= CUT for m in months]
        if gold and not (any(recent) if kind == "multi" else all(recent)):
            problems.append(f"{name} 날짜 규칙 위반: {dict(zip(gold, months))}")
        if kind == "multi":
            if len(gold) < 2:
                problems.append(f"{name} 근거가 2개 미만")
            for g in gold[1:]:  # 두 번째 자료의 번호가 질문에 드러나면 안 된다
                number_in_id = re.search(r"(?:pep-0*|pr-)(\d+)", g)
                if number_in_id and re.search(rf"\b{number_in_id.group(1)}\b", question):
                    problems.append(f"{name} 질문에 자료 번호가 드러남: {g}")
        row = {"id": name, "question": question, "type": kind, "answerable": bool(gold), "gold_evidence": gold,
               "reference_answer": reference, "split": "test2", "gold_created": sorted(set(months))}
        if kind == "multi":
            row["reference_items"] = False  # 근거가 3개여도 답에 나열할 항목이 아니다
        rows.append(row)

    counts = Counter("pr" if r["type"].startswith("pr_") else r["type"] for r in rows)
    if dict(counts) != QUOTA:
        problems.append(f"유형별 개수가 다름: {dict(counts)}")
    if len({r["question"] for r in rows}) != len(rows):
        problems.append("같은 질문이 있음")
    closed = [r["id"] for r in rows if r["type"].startswith("pr_") and records[r["gold_evidence"][0]]["meta"]["status"] == "closed"]
    if len(closed) != 10:
        problems.append(f"병합 없이 닫힌 PR 질문이 10개가 아님: {len(closed)}")
    if problems:
        raise SystemExit("\n".join(problems))

    with OUTPUT.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"질문 {len(rows)}개 -> {OUTPUT}")
    print("유형:", dict(counts), "| 닫힌 PR", len(closed))
    for row in rows:
        if row["type"] == "list":
            print(f"  {row['id']} 목록 근거 {len(row['gold_evidence'])}: {row['gold_evidence']}")
    repeated = {g: n for g, n in Counter(g for r in rows for g in r["gold_evidence"]).items() if n > 1}
    print("두 질문 이상에 쓴 근거:", repeated)


if __name__ == "__main__":
    main()
