"""Tests the workflow, above all what happens when something goes wrong."""
import copy
import hashlib

import metrics
from investigate import SAVED, decide, investigate, wants_change
from search import Library

data, lib, results = metrics.load(), Library(), []
fingerprint = lambda: hashlib.sha256(metrics.DATA.read_bytes()).hexdigest()
before = fingerprint()


def test(name, ok):
    results.append(bool(ok))
    print("PASS" if ok else "FAIL", "-", name)


def run(q, **kw):
    kw.setdefault("library", lib)
    return investigate(q, data=data, **kw)


class Empty:
    def search(self, q): return []


class Broken:
    calls = 0
    def search(self, q): self.calls += 1; raise ConnectionError


def writer_that(fails, how):
    """A pretend AI that gives a bad answer `fails` times, then a good one."""
    state = {"n": 0}
    def write(campaign, facts, chunks, problems):
        state["n"] += 1; state["told"] = problems
        a = copy.deepcopy(SAVED[campaign])
        if state["n"] <= fails: how(a)
        return a
    return write, state


def types_number(a): a["diagnosis"]["summary"] += " ROAS doubled to 9."
def fake_source(a): a["recommendations"]["recommendations"][0]["guidance_ids"] = ["D9.9"]
def fake_evidence(a): a["diagnosis"]["drivers"][0]["evidence_ids"] = ["E999"]
def says_caused(a): a["diagnosis"]["summary"] += " It was caused by mobile."
def crashes(a): raise TimeoutError
def no_sources(a):
    for r in a["recommendations"]["recommendations"]: r["guidance_ids"] = []


print("The normal path")
r = run("Why did ROAS drop for CMP_001?")
test("CMP_001 reaches a person with suggestions", r["status"] == "ready_for_review" and r["tries"] == 1)
test("CMP_012 reaches a person with suggestions", run("What happened to cmp 12?")["status"] == "ready_for_review")

print("\n1. The question is unclear")
test("no campaign named: asks which one, looks up nothing", (x := run("Why did performance drop?"))["status"] == "needs_answer" and x["steps"] == ["question"])
test("two campaigns named: asks which one", run("Compare CMP_001 and CMP_002")["status"] == "needs_answer")

print("\n2. The campaign doesn't exist")
test("CMP_099: says so and offers the list", (x := run("Why did CMP_099 drop?"))["status"] == "unknown_campaign" and "CMP_001" in x["message"])

print("\n3. There's too little data, or data is missing")
test("CMP_009: stops, says 5 days and 28 needed", (x := run("Why did CMP_009 drop?"))["status"] == "not_enough_data" and "only 5 days" in x["message"] and "28" in x["message"])
test("CMP_008: no false alarm, and warns about missing revenue", (x := run("Why did CMP_008 drop?"))["status"] == "no_change" and any("Revenue is missing" in n for n in x["notes"]))
test("CMP_007: says nothing important changed", run("What happened to CMP_007?")["status"] == "no_change")

print("\n4. The playbook has nothing useful, or is down")
w, _ = writer_that(9, no_sources)
test("no guidance: says so and still answers from the data", (x := run("Why did CMP_001 drop?", library=Empty(), writer=w))["status"] == "ready_for_review" and any("no playbook guidance" in n for n in x["notes"]))
test("no guidance, but the AI cites a source anyway: blocked", run("Why did CMP_001 drop?", library=Empty())["status"] == "numbers_only")
b = Broken()
test("search is down: tries twice, then names the failed step", (x := run("Why did CMP_001 drop?", library=b))["status"] == "step_failed" and b.calls == 2)

print("\n5. The answer fails the check")
for label, how in [("typed its own number", types_number), ("made-up source", fake_source), ("made-up evidence", fake_evidence), ("said 'caused by'", says_caused), ("timed out", crashes)]:
    w, s = writer_that(9, how)
    x = run("Why did CMP_001 drop?", writer=w)
    test(f"{label}, twice: numbers only, answer hidden", x["status"] == "numbers_only" and s["n"] == 2 and "answer" not in x)
w, s = writer_that(1, types_number)
test("fails once, then passes: shown, and the AI was told what was wrong", (x := run("Why did CMP_001 drop?", writer=w))["status"] == "ready_for_review" and x["tries"] == 2 and "number typed" in s["told"][0])

print("\n6. The user asks to change a campaign")
x = run("Raise the budget for CMP_001 now")
test("says it is read-only, then offers suggestions", "can't change" in x["notes"][0] and x["status"] == "ready_for_review")
test("'raise the budget now' with no campaign: read-only, and asks which one", (x := run("raise the budget now"))["status"] == "needs_answer" and "can't change" in x["notes"][0])
asks = ["Pause the worst ad in CMP_003", "please cut spend on CMP_002", "CMP_001: double the budget", "Can you turn off CMP_005?"]
normal = ["Why did spend increase for CMP_002?", "Did the budget change for CMP_001?", "What made CTR drop in CMP_003?"]
test("4 other change requests are recognized", all(map(wants_change, asks)))
test("3 normal questions are not mistaken for change requests", not any(map(wants_change, normal)))

print("\n7. The person decides")
r, log = run("Why did ROAS drop for CMP_001?"), []
test("reject without a reason: asks for one, logs nothing", decide(r, 1, "reject", "", log)[0].startswith("Please add") and not log)
test("reject the first: offers the second", (d := decide(r, 1, "reject", "Already checked", log))[1]["rank"] == 2)
test("reject the last one: asks what is missing", decide(r, 2, "reject", "Too slow", log) == ("What is missing from these suggestions?", None))
test("approve: logged with the time, no campaign changed", "No campaign was changed" in decide(r, 1, "approve", "", log)[0] and len(log) == 3 and log[-1]["time"])
test("the campaign data file is exactly the same after all tests", fingerprint() == before)

print(f"\n{sum(results)} of {len(results)} checks passed")
raise SystemExit(not all(results))
