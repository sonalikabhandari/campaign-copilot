"""Runs one investigation from start to finish, following the project's workflow. Read-only.

Question -> numbers -> enough data? -> what changed -> playbook -> write -> check -> person decides
Try it:  python investigate.py "Why did ROAS drop for CMP_001?"
"""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import metrics
from check_answers import check

MAX_TRIES = 2          # the first try plus one retry
MEANINGFUL = 0.10      # a ROAS change below 10% is treated as normal movement (proposed, not tested)
SAVED = json.loads(Path(__file__).with_name("saved_answers.json").read_text(encoding="utf-8"))["campaigns"]

VERBS = "raise|increase|lower|decrease|reduce|cut|pause|stop|start|change|move|shift|set|double|turn off|turn on|launch"
REQUEST = re.compile(rf"^(please |now |just |go ahead and |can you |could you |i want you to )*({VERBS})\b")
READ_ONLY = ("I can't change a campaign. I can draft a suggestion for you. "
             "Budget increases above 10% need the growth lead's approval.")


def wants_change(question):
    """True for an instruction such as 'raise the budget now', but not for 'why did spend increase?'."""
    text = re.sub(r"\b(for |on |in )?cmp[_\s-]?\d+\b", " ", question.lower())
    return any(REQUEST.match(" ".join(part.split())) for part in re.split(r"[.,:;!?]| and then ", text))


def find_campaigns(question):
    return sorted({f"CMP_{int(n):03d}" for n in re.findall(r"cmp[_\s-]?(\d+)", question.lower())})


def saved_writer(campaign, facts, chunks, problems):
    """Stands in for a live call to Claude, so the demo is free. A live version would also use `problems`."""
    return SAVED[campaign] if campaign in SAVED else None


def biggest_changes(facts, top=3):
    moved = [(i, e) for i, e in facts["evidence"].items() if e["change"] is not None and e["label"] != "Whole campaign" and e["metric"] == "ROAS"]
    return [i for i, e in sorted(moved, key=lambda x: -abs(x[1]["change"]))[:top]]


def investigate(question, data=None, library=None, writer=saved_writer):
    """Returns a result with a status, a message for the user, and the steps that ran."""
    data = metrics.load() if data is None else data
    out = {"status": None, "message": "", "notes": [], "steps": ["question"]}

    def stop(status, message):
        out.update(status=status, message=message)
        return out

    # 1. Is the question clear?
    if wants_change(question):
        out["notes"].append(READ_ONLY)
    names, known = find_campaigns(question), sorted(data.campaign_id.unique())
    if len(names) != 1:
        return stop("needs_answer", "Which campaign do you mean? " + ", ".join(names or known))
    campaign = names[0]
    if campaign not in known:
        return stop("unknown_campaign", f"I can't find {campaign}. Please choose one from this list: {', '.join(known)}")

    # 2. Code gets the numbers
    out["steps"].append("numbers")
    facts = metrics.analyse(data, campaign)
    out.update(campaign=campaign, facts=facts)
    out["notes"] += facts["warnings"]
    if not facts["enough_data"]:
        return stop("not_enough_data", f"{campaign} has only {facts['days']} days of data. I need {metrics.MIN_DAYS} to compare two periods.")

    # 3. Code finds what changed
    out["steps"].append("changes")
    roas = facts["evidence"]["E1"]
    if abs(roas["change"]) < MEANINGFUL:
        return stop("no_change", f"Nothing important changed. ROAS went from {roas['before']:.2f} to {roas['now']:.2f}.")
    out["biggest_changes"] = biggest_changes(facts)

    # 4. Search the playbook
    out["steps"].append("playbook")
    seg = facts["evidence"][out["biggest_changes"][0]]["label"]
    queries = SAVED.get(campaign, {}).get("queries") or [f"ROAS {'dropped' if roas['change'] < 0 else 'rose'}, mostly in {seg}. What should I check?"]
    chunks = None
    for _ in range(MAX_TRIES):
        try:
            if library is None:
                from search import Library
                library = Library()
            chunks = list(dict.fromkeys(c["chunk_id"] for q in queries for _, c in library.search(q)))
            break
        except Exception:
            library = None if library is None else library
    if chunks is None:
        return stop("step_failed", "The playbook search isn't working right now. Here are the numbers. Please try again.")
    if not chunks:
        out["notes"].append("I found no playbook guidance on this topic. Suggestions are based on your campaign data only.")
    out["retrieved"] = chunks

    # 5. AI writes, code checks. One retry, then numbers only.
    problems, valid_ids = [], set(chunks)
    for attempt in range(1, MAX_TRIES + 1):
        out["steps"] += ["write", "check"]
        try:
            answer = writer(campaign, facts, chunks, problems)
            if answer is None:
                return stop("numbers_only", "This demo has no saved explanation for this campaign. Here are the numbers.")
            problems = check(campaign, {**answer, "retrieved": chunks}, facts, valid_ids)
        except Exception as error:
            problems = [f"writing or checking failed: {type(error).__name__}"]
        if not problems:
            break
    out["tries"], out["problems"] = attempt, problems
    if problems:
        return stop("numbers_only", "I couldn't write a reliable explanation. Here are the numbers.")

    # 6. A person decides
    out["steps"].append("person decides")
    out["answer"] = answer
    return stop("ready_for_review", answer["diagnosis"]["summary"])


def decide(result, rank, decision, comment="", log=None):
    """Records a decision on one suggestion. It never changes a campaign."""
    log = [] if log is None else log
    if result["status"] != "ready_for_review":
        raise ValueError("There is nothing to decide on")
    if decision not in {"approve", "edit", "reject", "save"}:
        raise ValueError("Choose approve, edit, reject or save")
    suggestions = {r["rank"]: r for r in result["answer"]["recommendations"]["recommendations"]}
    if rank not in suggestions:
        raise ValueError("No such suggestion")
    if decision == "reject" and not comment.strip():
        return "Please add a short reason.", None
    log.append({"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "campaign": result["campaign"],
                "rank": rank, "decision": decision, "comment": comment})
    if decision != "reject":
        return "Recorded. No campaign was changed.", None
    rejected = {e["rank"] for e in log if e["campaign"] == result["campaign"] and e["decision"] == "reject"}
    left = [r for k, r in sorted(suggestions.items()) if k not in rejected]
    return ("Here is the next suggestion.", left[0]) if left else ("What is missing from these suggestions?", None)


if __name__ == "__main__":
    r = investigate(" ".join(sys.argv[1:]) or "Why did ROAS drop for CMP_001?")
    print("Steps:  ", " -> ".join(r["steps"]))
    print("Result: ", r["status"])
    for n in r["notes"]:
        print("Note:   ", n)
    print("Message:", r["message"])
    if r["status"] in ("ready_for_review", "numbers_only", "step_failed"):
        for i in ["E1", *r.get("biggest_changes", [])]:
            e = r["facts"]["evidence"][i]
            print(f"  {i} {e['label']}, {e['metric']}: {metrics.show(e['metric'], e['before'])} -> {metrics.show(e['metric'], e['now'])}")
    for s in r.get("answer", {}).get("recommendations", {}).get("recommendations", []):
        print(f"  {s['rank']}. {s['action']} (Source: {', '.join(s['guidance_ids']) or 'campaign data only'})")
