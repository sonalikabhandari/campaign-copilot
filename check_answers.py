"""Checks every saved answer against the project's rules. Stops with an error if one fails."""
import json, re, csv
import metrics

METRICS = {"spend", "impressions", "clicks", "CTR", "CPC", "conversions", "CPA", "ROAS"}
LEVELS = {"High", "Medium", "Low"}
ACTIONS = {"reallocate_budget", "pause_creative", "adjust_targeting", "launch_test", "get_more_data"}
DRIVER = {"rank", "dimension", "segment", "metric", "description", "evidence_ids", "confidence", "evidence_type"}
REC = {"rank", "driver_rank", "action_type", "action", "rationale", "evidence_ids", "guidance_ids", "impact_direction", "impact", "effort", "confidence", "caveats", "risks", "tag"}


def check(name, c, facts, chunk_ids):
    d, r = c["diagnosis"], c["recommendations"]
    bad = []
    def need(ok, msg):
        if not ok: bad.append(f"{name}: {msg}")
    need(set(d) == {"status", "summary", "drivers", "conflicts", "missing_data"}, "diagnosis fields")
    need(d["status"] in {"ok", "no_meaningful_change", "insufficient_data"}, "diagnosis status")
    need((d["status"] == "ok") == bool(d["drivers"]), "drivers only when status is ok")
    need(r["status"] in {"ok", "no_supported_action", "insufficient_data"}, "recommendation status")
    need(len(r["recommendations"]) <= 3, "at most three recommendations")
    drivers = {x["rank"]: x for x in d["drivers"]}
    for x in d["drivers"]:
        need(set(x) == DRIVER, "driver fields"); need(x["dimension"] in {"audience", "device", "creative"}, "dimension")
        need(x["metric"] in METRICS and x["confidence"] in LEVELS and x["evidence_type"] in {"Measured", "Estimated"}, "driver values")
    for x in r["recommendations"]:
        need(set(x) == REC, "recommendation fields"); need(x["action_type"] in ACTIONS and x["tag"] == "Suggested", "action type or tag")
        need({x["impact"], x["effort"], x["confidence"]} <= LEVELS, "levels")
        need(x["driver_rank"] in drivers or (x["driver_rank"] == 0 and x["action_type"] == "get_more_data"), "driver link (0 = data problem)")
        need(x["driver_rank"] == 0 or x["confidence"] == drivers[x["driver_rank"]]["confidence"], "confidence copied from driver")
        need(x["confidence"] != "Low" or x["action_type"] in {"launch_test", "get_more_data"}, "low confidence needs a test or data")
        need(set(x["guidance_ids"]) <= set(c["retrieved"]) <= chunk_ids, f"cites a section that was not retrieved {x['guidance_ids']}")
        need(x["guidance_ids"] or not c["retrieved"], "no playbook source cited, although some were found")
    order = [(["High", "Medium", "Low"].index(x["impact"]), ["High", "Medium", "Low"].index(x["confidence"]), ["Low", "Medium", "High"].index(x["effort"])) for x in r["recommendations"]]
    need(order == sorted(order), "ranking order")
    for x in d["drivers"] + r["recommendations"]:
        need(x["evidence_ids"] and set(x["evidence_ids"]) <= set(facts["evidence"]), "unknown evidence ID")
    prose = [d["summary"], *d["conflicts"], *d["missing_data"], *r["missing_data"], *[x["description"] for x in d["drivers"]]]
    for x in r["recommendations"]: prose += [x["action"], x["rationale"], *x["caveats"], *x["risks"]]
    for t in prose:
        need(not re.search(r"\d", t), f"number typed by the AI: {t}"); need("caused by" not in t.lower(), f"causal wording: {t}")
    return bad


if __name__ == "__main__":
    saved = json.load(open("saved_answers.json"))["campaigns"]
    ids = {r["chunk_id"] for r in csv.DictReader(open("knowledge_chunks.csv", encoding="utf-8-sig"))}
    data = metrics.load(); bad = []
    for n, c in saved.items(): bad += check(n, c, metrics.analyse(data, n), ids)
    print("\n".join(bad) or f"All {len(saved)} answers passed every check"); raise SystemExit(bool(bad))
