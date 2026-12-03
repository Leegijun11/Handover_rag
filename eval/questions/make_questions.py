"""평가 질문 세트를 만든다 (질문·정답 근거 ID·참고 답안).

원칙
- 질문은 실제 레코드를 읽고 만들었다. 정답 근거는 "답을 하는 데 충분한 레코드"의 ID이며, 같은 사실을 다른 레코드가 함께 담고 있을 수 있다(목록형은 스크립트로 계산).
- 정답 근거는 가능하면 gpt-4o-mini의 학습 시점(2023-10) 이후 자료로 한정했다.
- answerable=false 질문은 키워드 검색으로 자료에 답이 없음을 확인했다(아래 UNANSWERABLE_CHECKS).
- 질문은 레코드 문장을 그대로 베끼지 않고 바꿔 썼다.

실행: python make_questions.py  ->  eval/questions/questions.jsonl, 검증 결과 출력
"""
import json
import random
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECORDS = HERE.parent / "data" / "records" / "records.jsonl"
OUTPUT = HERE / "questions.jsonl"

records = {}
for line in RECORDS.read_text(encoding="utf-8").splitlines():
    record = json.loads(line)
    records[record["evidence_id"]] = record


def computed(predicate) -> list[str]:
    return [i for i, r in records.items() if predicate(r)]


# ---- 목록형 질문의 정답 근거를 스크립트로 계산 ----
sphinx_8 = computed(lambda r: r["source"] == "pr" and re.search(r"Update sphinx requirement from .* to ~=8\.", r["text"]))
core_team_adds = computed(
    lambda r: r["source"] == "pr"
    and r["meta"]["created_at"] >= "2026-01-01"
    and re.search(r"\] Add .*? to ['`\"]*core-team", r["text"].split("\n")[0])
    and not re.search(r"table|section|template", r["text"].split("\n")[0], re.I)
)
pep667_2024 = computed(
    lambda r: r["source"] == "minutes" and r["evidence_id"].startswith("minutes-2024")
    and re.search(r"PEP 667|pep-0667", r["text"])
)

# (type, question, gold_evidence, reference_answer)
RAW = [
    # ---- PR 사실 (상태·작성자·날짜) ----
    ("pr_fact", "Who wrote the devguide PR telling people building Python 3.10 or older on macOS with Homebrew to pass --with-dbmliborder?", ["pr-1433"], "encukou (merged 2024-10-09)"),
    ("pr_fact", "Which contributor documented the custom CVE, CWE and PyPI roles in the devguide, and was that change merged?", ["pr-1307"], "hugovk; merged"),
    ("pr_fact", "Who opened the PR that added Ned Batchelder to the core team list, and which Discourse thread did it reference for the promotion vote?", ["pr-1357"], "hugovk; the 'Vote to promote Ned Batchelder' thread (topic 57668)"),
    ("pr_fact", "What happened to the proposal that inlined concrete do/don't NEWS entry examples under 'Changes that require NEWS entries'? Who wrote it?", ["pr-1906"], "Closed without being merged; written by muhammad-a-dev"),
    ("pr_fact", "Which PR by Mariatta rewrote the guidance on writing news entries, and when was it merged?", ["pr-1928"], "PR #1928, merged 2026-10-21"),
    ("pr_fact", "What was the outcome of the attempt to change the Hindi translation coordinator, and who proposed it?", ["pr-1637"], "Closed, not merged; proposed by himanshugarg"),
    ("pr_fact", "Who submitted the change removing the .exe extension from the Mac tab of the setup guide, and was it accepted?", ["pr-1284"], "ryanparsa; closed without merge"),
    ("pr_fact", "Who proposed moving inactive experts to emeritus status in the Experts Index, and when did that change finally get merged?", ["pr-1635"], "AA-Turner; merged 2026-03-13"),
    ("pr_fact", "Who clarified that performance improvements should not be backported to maintenance branches?", ["pr-1826"], "gaborbernat (merged 2026-06-07)"),
    ("pr_fact", "Which devguide PR dropped the Portuguese translation, and who authored it?", ["pr-1670"], "PR #1670 by StanFromIreland"),
    ("pr_fact", "When was the link to the decommissioned Python Cookbook removed from the devguide, and by whom?", ["pr-1481"], "2024-12-15 by hugovk"),
    # ---- PR 내용 ----
    ("pr_content", "What observation led to switching the devguide's CI to install packages with uv?", ["pr-1369"], "Re-packing the cache on a recent PR took more time than the actual job; GitHub runners have fast connections and few packages are used"),
    ("pr_content", "Which OpenSSL version did the devguide pin before a 2024 update, and what was the latest release the contributor cited?", ["pr-1349"], "It pinned 3.0; the latest was 3.3.1 (July 2024); the change pins 3"),
    ("pr_content", "Why did a PR switch the devguide wording to say 'feature release'?", ["pr-1328"], "'Feature release/version' is the terminology used in the development cycle page and in PEP 602"),
    ("pr_content", "Which PR removed the word 'changeset' from the contributor documentation, and what replaced it?", ["pr-1446"], "PR #1446; 'changeset' removed, 'patch' kept only for textual diffs, otherwise 'pull request', 'fix' or 'contribution'"),
    ("pr_content", "Why did a PR assign random ephemeral ports to the live-reloading docs servers in the makefile?", ["pr-1327"], "To avoid clashes when running htmllive for devguide, CPython docs and PEPs at the same time (port 49152-65535)"),
    ("pr_content", "What search problem did the PR adding a 'diataxis' index entry fix?", ["pr-1301"], "Searching for 'diataxis' without the accented a returned no results (fixes issue #1272)"),
    ("pr_content", "Why were the mailing list links in the devguide updated in early 2026?", ["pr-1741"], "The C API mailing list was retired and discussions moved to Discourse; Mailman 2 lists were archived or migrated to Mailman 3"),
    ("pr_content", "What extra sentence was added when the no-force-push advice became linkable?", ["pr-1687"], "'When the PR is merged, everything will be squashed into a single commit.'"),
    ("pr_content", "Why did a PR change link texts to page titles in the core developer pages?", ["pr-1532"], "To avoid 'Duplicate explicit target name' warnings caused by repeated 'here' links"),
    # ---- PR 목록 (정답 근거를 스크립트로 계산) ----
    ("list", "Which devguide PRs bumped the Sphinx requirement to an 8.x version?", sphinx_8, "All PRs titled 'Update sphinx requirement ... to ~=8.x' (computed)"),
    ("list", "Which PRs opened in 2026 added a person to the core-team list?", core_team_adds, "PRs from 2026 whose title adds a person to core-team / core-team.csv (computed)"),
    # ---- 회의록 ----
    ("minutes", "On which date did the Steering Council accept the Python Configuration C API proposal?", ["minutes-2024-08-28"], "2024-08-28 (PEP 741)"),
    ("minutes", "What did the Steering Council note about Python 3.13 RC3 and the incremental garbage collector in early October 2024?", ["minutes-2024-10-02"], "RC3 was released with the incremental GC rolled back"),
    ("minutes", "Whom did the Steering Council accept for core developer promotion in September 2024?", ["minutes-2024-09-18"], "Kirill Podoprigora"),
    ("minutes", "What did the Steering Council consider for hosting the 2025 Core Developer Sprint, and how much advance notice was needed for invitees?", ["minutes-2024-09-18"], "Arm's proposal to host in Cambridge UK; six months of advance notice"),
    ("minutes", "What did the Developer in Residence report about required PR reviews at the end of October 2024?", ["minutes-2024-10-30"], "Required reviews for PRs were implemented but not disruptive; the 'Do not merge' check was renamed; ARM runners were being added"),
    ("minutes", "Who wrote the July 2024 Steering Council update as Communications Liaison?", ["minutes-2024-07-31"], "Velda Kiara"),
    ("minutes", "How many people applied for the part-time note-taking job the Steering Council advertised in early 2024?", ["minutes-2024-01-02-03-january-through-march-2024-sc-update-c01"], "At least 20"),
    ("list", "In which 2024 Steering Council meeting notes was PEP 667 discussed?", pep667_2024, "All 2024 minutes records that mention PEP 667 (computed)"),
    # ---- PEP 메타 (헤더) ----
    ("pep_meta", "Who is the 3.14 release manager and author of the Python 3.14 release schedule PEP?", ["doc-pep-0745-c01"], "Hugo van Kemenade (PEP 745)"),
    ("pep_meta", "What is the status of the proposal to add Py_OMIT_LEGACY_API to the C API, and who wrote it?", ["doc-pep-0743-c01"], "Rejected; Victor Stinner and Petr Viktorin (PEP 743)"),
    ("pep_meta", "Who wrote the Packaging Council governance PEP and what is its status?", ["doc-pep-0772-c01"], "Barry Warsaw, Deb Nicholson, Pradyun Gedam; Accepted (PEP 772)"),
    ("pep_meta", "Who authored the PEP about Emscripten support and who sponsored it?", ["doc-pep-0776-c01"], "Hood Chatham; sponsor Lukasz Langa (PEP 776)"),
    ("pep_meta", "Who are the authors of the PEP that made the default REPL better, and what is its status?", ["doc-pep-0762-c01"], "Pablo Galindo Salgado, Lukasz Langa, Lysandros Nikolaou, Emily Morehouse-Valcarcel; Final (PEP 762)"),
    # ---- 여러 자료를 걸치는 질문 ----
    ("multi", "Who wrote the PEP that the Steering Council accepted on 28 August 2024, and which Python version does it target?", ["minutes-2024-08-28", "doc-pep-0741-c01"], "Victor Stinner; Python 3.14 (PEP 741)"),
    ("multi", "Barry opened a thread about restructuring the stdlib docs by citing a PEP the Steering Council had considered. Who authored that PEP and what is its status?", ["disc-102506-1", "doc-pep-0728-c01"], "PEP 728 by Zixuan James Li; Final"),
    ("multi", "Which devguide PR listed the GitHub ids of Emscripten platform supporters, and who authored the PEP that now describes Emscripten support?", ["pr-1267", "doc-pep-0776-c01"], "PR #1267 (pmp-p); PEP 776 by Hood Chatham"),
    # ---- 토론 ----
    ("discussion", "Where do the '<unknown>' warnings in a nitpicky Sphinx build of the CPython docs come from?", ["disc-44952-3"], "Most likely the limited-api-list directive in Doc/c-api/stable.rst implemented in c_annotations.py"),
    ("discussion", "Why can't --keep-going be used with sphinx-autobuild in the docs live build?", ["disc-44502-2"], "Only certain options are passed on to sphinx and --keep-going is not one of them"),
    ("discussion", "Who started the 2026 discussion on moving the core-mentorship mailing list to Discord?", ["disc-108104-1"], "Stanfromireland"),
    ("discussion", "What was reported about docs.python.org/3.14 in May 2024 and could others reproduce it?", ["disc-53058-1", "disc-53058-2", "disc-53058-3"], "The reporter got a 404 after a docs update; others saw it working, so it may have been a temporary glitch or caching issue"),
    ("discussion", "Why was the idea of a function list in the docs navigation pane not adopted?", ["disc-84788-2"], "A similar summary table was tried recently but found too cluttered and turned off"),
    ("discussion", "Was CPython taking part in Google Summer of Code 2025, and how was that settled in the thread?", ["disc-86300-2", "disc-86300-3"], "One reply said it was not, another linked pages showing the Python Software Foundation participates"),
    ("discussion", "Why is moving the Python versions table from the devguide into docs.python.org problematic?", ["disc-48000-3"], "The table is already maintained on python.org downloads; docs.python.org content is generated per release branch and frozen as releases reach end of life"),
    ("discussion", "What reason did hugovk give for splitting the stdlib docs into smaller pages?", ["disc-102506-2"], "It helps SEO so people find what they need faster; old links need redirects or orphan pages"),
    ("discussion", "How strictly should the 79-character limit in PEP 8 be applied, according to the reply in the 2026 newline question thread?", ["disc-107847-2"], "PEP 8 is a guideline; follow whatever you prefer and wrap if you are at the edge"),
    ("discussion", "According to Steve Dower, what is the platform module mainly meant for?", ["disc-70900-2"], "Diagnostic information to be read by humans, such as for log files; most data should be treated as opaque strings"),
    ("discussion", "When and where was the February 2024 documentation community meeting held?", ["disc-44663-1"], "Tuesday 6 February 2024 at 20:00 UTC on Google Meet"),
    ("discussion", "Who planned the Tamil translation of the Python docs, and with which organizations?", ["disc-106547-1"], "Hari (nammahari) from FOSS United Foundation together with ChennaiPy"),
    ("discussion", "How did the reporter notice that docs.python.org was down in October 2026?", ["disc-109303-3"], "CI failures: the intersphinx objects.inv download was failing"),
    ("discussion", "In the dataclasses field() documentation thread, what is the difference between hash=False and hash=None?", ["disc-80716-2"], "False excludes the field from the hash; None uses the value of compare"),
    # ---- 답이 없는 질문 (자료에 근거가 없음) ----
    ("unanswerable", "What salary was offered for the Steering Council's part-time Communications Liaison role?", [], "Not in the corpus"),
    ("unanswerable", "What did the Steering Council decide in its December 2024 meetings?", [], "Not in the corpus (the notes end in October 2024)"),
    ("unanswerable", "How many votes did Ned Batchelder receive in his core developer promotion vote?", [], "Not in the corpus (only the PR that added him is present)"),
    ("unanswerable", "Why was the PR that removed the .exe extension from the Mac tab closed without merging?", [], "Not in the corpus (PR text only; review comments were not collected)"),
    ("unanswerable", "What was the registration fee for the 2025 Core Developer Sprint?", [], "Not in the corpus"),
    ("unanswerable", "Who reviewed and approved the OpenSSL version bump PR in the devguide?", [], "Not in the corpus (reviews were not collected)"),
]

SC_Q1 = "minutes-2024-01-02-03-january-through-march-2024-sc-update-c01"
SC_Q2 = "minutes-2024-01-02-03-january-through-march-2024-sc-update-c02"
SC_Q2B = "minutes-2024-04-05-06-april-through-june-19-2024-steering-coun-c01"

# 2차 보강: 여러 자료를 걸치는 질문, 회의록, PR, 토론, PEP 헤더, 답 없음
RAW2 = [
    # ---- 여러 자료를 걸치는 질문 (자료끼리 실제로 링크된 경우만) ----
    ("multi", "Early in 2024 the Steering Council rejected a proposal that would let modules define attribute-setting hooks. Who authored it and what is its status?", [SC_Q1, "doc-pep-0726-c01"], "Sergey B Kirpichev; Rejected (PEP 726)"),
    ("multi", "Which Android-support PEP did the Steering Council accept in early 2024, and who wrote it?", [SC_Q2, "doc-pep-0738-c01"], "Malcolm Smith (PEP 738)"),
    ("multi", "The Steering Council deferred a multiple-interpreters PEP in early 2024 and asked for a PyPI module first. Who authored it and what is its status now?", [SC_Q2, "doc-pep-0734-c01"], "Eric Snow; Final (PEP 734)"),
    ("multi", "Who authored the TypeIs type-narrowing PEP that the Steering Council accepted on the Typing Council's recommendation?", [SC_Q2, "doc-pep-0742-c01"], "Jelle Zijlstra (PEP 742)"),
    ("multi", "What happened to the proof-of-concept contributor's guide PR, and who started the Discourse thread about refactoring the devguide into a contribution guide?", ["pr-1388", "disc-63409-1"], "PR #1388 by willingc was closed on 2024-10-10; the thread was started by nedbat"),
    ("multi", "Who asked to take over as coordinator of the Marathi translation, and which PR updated the owner links afterwards?", ["pr-1889", "disc-108673-1"], "satvikmudgal proposed it; PR #1889 by sanketgarade (merged 2026-08-21)"),
    ("multi", "Which PR added Telugu to the table of translations, and in which discussion was that translation being prepared?", ["pr-1978", "disc-110085-9"], "PR #1978 by divya0795; the 'Telugu Translation for Python Documentation' thread"),
    ("multi", "What did the Editorial Board decide about function signatures in the style guide, and which PR recorded the decision?", ["pr-1344", "disc-81003-1"], "Signatures in the docs should show slash and star where needed; PR #1344 by nedbat"),
    ("multi", "Who are the first listed authors of the PEP behind the 'T-Strings doc' thread?", ["disc-93654-1", "doc-pep-0750-c01"], "Jim Baker, Guido van Rossum, Paul Everitt, Koudai Aono, Lysandros Nikolaou and others (PEP 750, Template Strings)"),
    ("multi", "What does the PEP mentioned in the math documentation thread propose, and what is its status?", ["disc-93166-1", "doc-pep-0791-c01"], "PEP 791 adds a math.integer submodule for integer-specific functions; Final"),
    # ---- 회의록 ----
    ("minutes", "What did the Steering Council conclude about the calendar versioning PEP in mid October 2024?", ["minutes-2024-10-16", "minutes-2024-10-23"], "Opinions were mixed with no community consensus, so the decision was deferred to the next Steering Council (PEP 2026)"),
    ("minutes", "Which venue did the Steering Council decide to go ahead with for the 2025 Core Developer Sprint in mid October 2024?", ["minutes-2024-10-16"], "Arm's offer to host in Cambridge UK"),
    ("minutes", "How secure did the Steering Council consider Developer in Residence funding at the start of September 2024?", ["minutes-2024-09-04"], "Funding appeared secure for the near future"),
    ("minutes", "What change to code review for core developers did the Steering Council discuss on 4 September 2024?", ["minutes-2024-09-04"], "Mandatory core developer PR reviews, starting with new features only"),
    ("minutes", "What did the Steering Council decide in October 2024 about removing commit rights from inactive core developers?", ["minutes-2024-10-16"], "Defer the discussion to the next Steering Council to avoid confusion with the upcoming elections"),
    ("minutes", "Which PEP did the Steering Council accept in its April to June 2024 update after much discussion, and why?", [SC_Q2B], "PEP 667 (Consistent views of namespaces); the alternatives were considered worse in the long run"),
    ("minutes", "What did the Steering Council decide about the Python configuration C API PEP in its April to June 2024 update?", [SC_Q2B], "Postpone it until Python 3.14 (PEP 741)"),
    # ---- PR ----
    ("pr_fact", "What is the status of the PR adding guidance for coordinating work on an issue, and who opened it?", ["pr-1980"], "Open; opened by iamnicocr"),
    ("pr_content", "Why did a late 2026 PR add instructions about the Co-authored-by commit trailer for coding agents?", ["pr-1987"], "Co-authored-by should credit a real person, not AI tools; added to the CPython AGENTS.md and the devguide AI tools section (Mariatta, open)"),
    ("pr_content", "How did the PR revising the 'Backporting merged changes' guide propose to change it?", ["pr-1819"], "Expand the instructions focusing on cherry-picker instead of full manual git steps, and link it from the failed-backport template (StanFromIreland)"),
    ("pr_content", "What duplication did the PR consolidating interactive prompt guidance remove?", ["pr-1924"], "The guidance lived in two places without cross-links; the style guide keeps it and the markup section links to it"),
    ("pr_fact", "Was the PR documenting --with-openssl-rpath=auto for Unix builds merged, and who wrote it?", ["pr-1731"], "No, it was closed on 2026-04-20; written by Vikash-Kumar-23"),
    ("pr_content", "Why did the PR adding a note about abbreviations to the style guide start as a draft?", ["pr-1844"], "It conflicted with PR #1828, which was already approved and should merge first (sirosen)"),
    ("pr_content", "What problem on Ubuntu 24.04 did a 2026 PR fix in the source-package setup instructions?", ["pr-1885"], "/etc/apt/sources.list is only a stub there because sources moved to /etc/apt/sources.list.d/ubuntu.sources (deb822 format)"),
    ("pr_content", "What did the PR simplifying the landing page for new contributors change?", ["pr-1827"], "Removed the redundant intermediate 'Contributing' title and reflowed the introduction to be more encouraging (StanFromIreland)"),
    ("pr_content", "Which PR restructured the devguide index page to be more introductory and what moved to the bottom?", ["pr-1748"], "PR #1748; less relevant sections such as alternative implementations were moved to the bottom and the version section stub removed"),
    ("pr_content", "What did the sanitizer documentation PR remove and why?", ["pr-1926"], "The long Clang setup instructions; the devguide is not the place for them and the information is readily available"),
    ("pr_content", "Why did a PR recommend anonymous hyperlinks in the RST markup guidance?", ["pr-1709"], "To avoid clashes in target names, using a double trailing underscore (hugovk)"),
    ("pr_fact", "Who changed the EBNF abbreviation to PEG in the devguide and was it merged?", ["pr-1639"], "nybblista; merged on 2025-08-17"),
    ("pr_content", "What did the PR about the Discourse category for repository addition discussions suggest, and why?", ["pr-1934"], "Switch from the Committers category, which is restricted to core team members, to Core Development (StanFromIreland, open)"),
    ("pr_fact", "What did the PR about the garbage collector design doc link propose, and what was its outcome?", ["pr-1424"], "It proposed linking to the latest dev version instead of the fixed 3.8 docs; it was closed without merge"),
    ("pr_content", "What guidance did the 2024 PR on compiler warning tracking add to the devguide?", ["pr-1364"], "How to remediate failures of the new compiler warning tracking tooling in CPython CI, as new security-related warnings are introduced (nohlson, merged 2024-08-24)"),
    ("pr_fact", "What happened to the PR proposing guidance on using the configure cache -C for faster rebuilds?", ["pr-1518"], "It was closed on the day it was opened (2025-02-20); written by RSzipper"),
    # ---- 토론 ----
    ("discussion", "Why did a January 2024 poster think asyncio-eventloop.rst was unreferenced, and what was the real cause?", ["disc-43375-2", "disc-43375-3"], "It is referenced in Doc/library/asyncio.rst; the poster's find/xargs command was wrong (-print0 without -0)"),
    ("discussion", "What did Guido say about the exception ordering example in the tutorial confusion thread?", ["disc-97456-2"], "It is both: if the exception classes are related by inheritance, the order of the except clauses matters"),
    ("discussion", "Why were 'in' and 'type' highlighted in the enum syntax example in the January 2024 thread?", ["disc-43979-2"], "The highlighter behaved correctly: they are a keyword and a builtin in that input; Discourse shows the same"),
    ("discussion", "What did encukou ask the poster of the Future.cancel wording suggestion to do?", ["disc-108328-2"], "Open a pull request"),
    ("discussion", "What related project did Jelle suggest to someone comparing modules with their rst files to find undocumented parts?", ["disc-43658-2"], "Finding things that are documented but missing from typeshed"),
    ("discussion", "Who was suggested as a person to talk to about using the Diataxis framework for Python documentation?", ["disc-92478-3"], "DanieleProcida"),
    ("discussion", "What objection was raised to linking personal blogs from the Python docs in the 2026 thread?", ["disc-107890-4"], "The docs should be about Python, not about exposing or highlighting a particular person or how to hire them"),
    ("discussion", "How does Barry avoid retyping configure arguments for the combinations he uses?", ["disc-60675-3"], "He keeps a little sh script collecting the common arguments"),
    # ---- PEP 헤더 ----
    ("pep_meta", "Who wrote the PEP defining a file format to record Python dependencies for reproducible installation, and what is its status?", ["doc-pep-0751-c01"], "Brett Cannon; Final (PEP 751)"),
    ("pep_meta", "Who is the first listed author of the safe external debugger interface PEP and what is its status?", ["doc-pep-0768-c01"], "Pablo Galindo Salgado; Final (PEP 768)"),
    ("pep_meta", "Who wrote the PEP on criteria for supported status of free-threaded Python and what is its status?", ["doc-pep-0779-c01"], "Thomas Wouters; Final (PEP 779)"),
    ("pep_meta", "Who authored the PEP disallowing return, break and continue that exit a finally block?", ["doc-pep-0765-c01"], "Irit Katriel and Alyssa Coghlan; Final (PEP 765)"),
    ("pep_meta", "Who wrote the PEP for a Python installation manager for Windows, and what is its status?", ["doc-pep-0773-c01"], "Steve Dower; Final (PEP 773)"),
    # ---- 답이 없는 질문 ----
    ("unanswerable", "Who approved the PR that switched the devguide CI to install packages with uv?", [], "Not in the corpus (reviews were not collected)"),
    ("unanswerable", "What was the vote tally when the Steering Council deferred the multiple-interpreters PEP?", [], "Not in the corpus"),
    ("unanswerable", "What did the Steering Council discuss in its January 2025 meetings?", [], "Not in the corpus (the notes end in October 2024)"),
    ("unanswerable", "Who authored PEP 9001?", [], "No such PEP in the corpus"),
    ("unanswerable", "How many people attended the February 2024 documentation community meeting?", [], "Not in the corpus"),
    ("unanswerable", "How much money was budgeted for Developers in Residence in 2025?", [], "Not in the corpus (the notes only mention budget planning)"),
    ("unanswerable", "What is the email address of the Steering Council's Communications Liaison?", [], "Not in the corpus"),
    ("unanswerable", "How long did the Steering Council meeting on 4 September 2024 last?", [], "Not in the corpus"),
]

# 답이 없는 질문이 정말 자료에 없는지 확인하는 키워드 (모두 포함하는 레코드 수가 0에 가까워야 함)
UNANSWERABLE_CHECKS = {
    "salary of liaison": (["salary", "liaison"], 0),
    "SC December 2024 minutes": (["minutes-2024-12"], 0),
    "SC 2025 minutes": (["minutes-2025"], 0),
    "Ned votes": (["batchelder", "votes"], 0),
    "sprint registration fee": (["registration fee"], 0),
    "vote tally": (["tally"], 0),
    "PEP 9001": (["doc-pep-9001"], 0),
    "attendance": (["attendance"], 0),
    "DiR budget amount": (["developer in residence", "budget", "$"], 0),
    "liaison email": (["velda", "@"], 0),
    "meeting duration": (["meeting", "lasted"], None),
    "uv PR approval": (["uv", "approved by"], None),
}


def created_of(evidence_id: str) -> str:
    record = records[evidence_id]
    if record["source"] in ("pr", "discussion"):
        return record["meta"]["created_at"][:10]
    if record["source"] == "minutes":
        match = re.match(r"minutes-(\d{4})", evidence_id)
        return match.group(1) if match else "?"
    match = re.search(r"^Created:\s*(.+)$", record["text"], re.M)
    return match.group(1).strip() if match else "?"


def main() -> None:
    problems = []
    questions = []
    for number, (kind, question, gold, reference) in enumerate(RAW + RAW2, 1):
        missing = [g for g in gold if g not in records]
        if missing:
            problems.append(f"q{number:03d} 정답 근거 없음: {missing}")
        if kind in ("list", "minutes_list") and not gold:
            problems.append(f"q{number:03d} 목록형인데 정답 근거가 비어 있음")
        questions.append(
            {
                "id": f"q{number:03d}",
                "question": question,
                "type": kind,
                "answerable": kind != "unanswerable",
                "gold_evidence": gold,
                "reference_answer": reference,
                "gold_created": sorted({created_of(g) for g in gold if g in records}),
            }
        )

    # 개발용(dev)/최종용(final) 분리: 유형별로 약 30%를 dev로 (고정 시드)
    rng = random.Random(42)
    by_type: dict[str, list[dict]] = {}
    for item in questions:
        by_type.setdefault(item["type"], []).append(item)
    for items in by_type.values():
        rng.shuffle(items)
        cut = max(1, round(len(items) * 0.3))
        for index, item in enumerate(items):
            item["split"] = "dev" if index < cut else "final"

    with OUTPUT.open("w", encoding="utf-8") as file:
        for item in questions:
            file.write(json.dumps(item, ensure_ascii=False) + "\n")

    print(f"질문 {len(questions)}개 -> {OUTPUT}")
    counts = {}
    for item in questions:
        counts.setdefault(item["type"], {"dev": 0, "final": 0})[item["split"]] += 1
    for kind, c in counts.items():
        print(f"  {kind:<13} dev {c['dev']:>2} / final {c['final']:>2}")
    print("목록형 계산 결과:")
    print("  sphinx 8.x   :", sphinx_8)
    print("  core team    :", core_team_adds)
    print("  PEP 667 2024 :", pep667_2024)
    print("답 없음 검증:")
    for name, (terms, expected) in UNANSWERABLE_CHECKS.items():
        hits = [i for i, r in records.items() if all(t.lower() in (r["text"] + i).lower() for t in terms)]
        print(f"  {name}: {len(hits)}개 {hits[:3]}")
    old = [q["id"] for q in questions if q["answerable"] and q["type"] not in ("pep_meta",)
           and any(d[:4].isdigit() and d[:4] < "2024" for d in q["gold_created"])]
    print("정답 근거 중 2024년 이전 자료가 섞인 질문:", old)
    if problems:
        print("문제:", *problems, sep="\n  ")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
