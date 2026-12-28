"""Campaign copilot demo. Read-only, synthetic data, AI answers written in advance."""
import json
from datetime import datetime, timezone
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

import metrics
from search import Library, MIN_SCORE

st.set_page_config(page_title="Campaign copilot", page_icon="📊", layout="wide")
CAMPAIGNS = {"CMP_001": "CMP_001 · Meta Ads", "CMP_012": "CMP_012 · Meta Ads",
             "CMP_008": "CMP_008 · Google Ads", "CMP_009": "CMP_009 · TikTok Ads"}
ACTIONS = {"reallocate_budget": "Move budget", "pause_creative": "Pause an ad", "adjust_targeting": "Adjust targeting",
           "launch_test": "Run a test", "get_more_data": "Investigate first"}
safe = lambda t: t.replace("$", "\\$")   # a plain $ would be read as a formula


@st.cache_data
def get_data():
    return metrics.load()


@st.cache_data
def get_answers():
    return json.loads(Path(__file__).with_name("saved_answers.json").read_text(encoding="utf-8"))


@st.cache_data
def get_chunks():
    d = pd.read_csv(Path(__file__).with_name("knowledge_chunks.csv"), encoding="utf-8-sig")
    return d.set_index("chunk_id").to_dict("index")


@st.cache_resource(show_spinner="Loading the search model (the first time takes a little longer)...")
def get_library():
    return Library()


def evidence_table(facts, ids):
    rows = []
    for i in ids:
        e = facts["evidence"][i]
        rows.append({"ID": i, "What": e["label"], "Metric": e["metric"][0].upper() + e["metric"][1:], "Before": metrics.show(e["metric"], e["before"]),
                     "Now": metrics.show(e["metric"], e["now"]), "Change": metrics.show_change(e["metric"], e["now"], e["before"]) or "n/a"})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def sources(ids):
    chunks = get_chunks()
    for i in ids:
        with st.expander(f"Playbook source {i}: {chunks[i]['section_title']}"):
            st.markdown(safe(chunks[i]["text"]))
            st.caption(f"From {chunks[i]['doc_title']} ({chunks[i]['doc_type']})")


def trend(facts):
    d = facts["daily"].groupby("date")[["attributed_revenue", "spend"]].sum()
    d = (d.attributed_revenue / d.spend).rename("ROAS")
    start, end = facts["periods"]["before"][0], facts["periods"]["current"][1]
    d = d[d.index >= start].reindex(pd.date_range(max(start, d.index.min()), end)).rename_axis("date").reset_index()
    base = alt.Chart(d).encode(x=alt.X("date:T", title=None, axis=alt.Axis(format="%b %d", tickCount={"interval": "day", "step": 1 if len(d) < 10 else 4})))
    line = base.mark_line(point=True, color="#2a78d6").encode(
        y=alt.Y("ROAS:Q", scale=alt.Scale(zero=True)), tooltip=[alt.Tooltip("date:T", format="%b %d"), alt.Tooltip("ROAS:Q", format=".2f")])
    layers = [line]
    if facts["enough_data"]:
        now = pd.DataFrame({"a": [facts["periods"]["current"][0]], "b": [end]})
        layers.insert(0, alt.Chart(now).mark_rect(opacity=0.12, color="#888").encode(x="a:T", x2="b:T"))
    st.altair_chart(alt.layer(*layers).properties(height=240), width="stretch")
    st.caption("Daily ROAS. The shaded area is the current period." + (" Gaps are days with missing revenue." if facts["daily"].date.nunique() < facts["days"] else "") if facts["enough_data"] else "Daily ROAS since launch.")


def recommendation(campaign, rec, facts):
    with st.container(border=True):
        st.markdown(f"**{rec['rank']}. {rec['action']}**")
        st.caption(f"Suggested · {ACTIONS[rec['action_type']]} · Impact: {rec['impact']} · Confidence: {rec['confidence']} · Effort: {rec['effort']}")
        st.write(rec["rationale"])
        way = {"up": "should go up", "down": "should go down", "unclear": "direction unclear"}[rec["impact_direction"]["direction"]]
        st.markdown(f"**Expected effect:** {rec['impact_direction']['metric']} {way}")
        for label, items in (("Keep in mind", rec["caveats"]), ("Risk", rec["risks"])):
            for t in items:
                st.markdown(f"**{label}:** {t}")
        with st.expander("Numbers behind this"):
            evidence_table(facts, rec["evidence_ids"])
        sources(rec["guidance_ids"])
        key = f"{campaign}-{rec['rank']}"
        choice = st.radio("Your decision", ["Approve", "Edit", "Reject", "Save for later"], horizontal=True, index=None, key=f"c{key}")
        if choice:
            text = st.text_area("Edited action", rec["action"], key=f"e{key}") if choice == "Edit" else rec["action"]
            note = st.text_input("Comment (required to reject)" if choice == "Reject" else "Comment (optional)", key=f"n{key}")
            if st.button("Record decision", key=f"b{key}"):
                if choice == "Reject" and not note.strip():
                    st.error("Add a short reason before rejecting.")
                else:
                    st.session_state.setdefault("log", []).append({"Time (UTC)": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"), "Campaign": campaign,
                        "Decision": choice, "Suggested action": rec["action"], "Final action": text, "Comment": note})
                    st.success("Recorded. No campaign was changed.")


def diagnosis_page():
    campaign = st.selectbox("Choose a campaign", CAMPAIGNS, format_func=CAMPAIGNS.get)
    facts, answer = metrics.analyse(get_data(), campaign), get_answers()["campaigns"][campaign]
    d, r = answer["diagnosis"], answer["recommendations"]
    now, before = facts["overall"]["now"], facts["overall"]["before"]
    span = lambda k: " to ".join(x.strftime("%b %d") for x in facts["periods"][k])
    st.subheader("Why did ROAS change, and what should I do next?")
    st.caption((f"{span('current')} compared with {span('before')}" if before else f"{facts['days']} days of data") + " · Pacific time · USD · 7-day click attribution")
    for w in facts["warnings"]:
        st.warning(w)
    cols = st.columns(5)
    for col, m in zip(cols, ["ROAS", "Spend per day", "CTR", "Conversion rate", "CPA"]):
        change = metrics.show_change(m, now[m], before[m]) if before else ""
        col.metric(m, metrics.show(m, now[m]).replace("$", "\\$"), change or None,
                   delta_arrow="off" if change == "no change" else "auto", delta_color="off" if m == "Spend per day" or change == "no change" else "inverse" if m == "CPA" else "normal")
    trend(facts)

    st.markdown("### What happened")
    st.write(d["summary"])
    if campaign == "CMP_008":
        evidence_table(facts, ["E1", "E31"])
    for x in d["drivers"]:
        with st.container(border=True):
            st.markdown(f"**Likely contributor {x['rank']}: {x['segment']}** ({x['dimension']})")
            st.caption(f"{x['evidence_type']} from the data · Confidence: {x['confidence']}")
            st.write(x["description"])
            evidence_table(facts, x["evidence_ids"])
    for t in d["conflicts"]:
        st.info(f"**Conflicting signal:** {t}")
    for t in d["missing_data"]:
        st.markdown(f"**Not known:** {t}")

    st.markdown("### Suggested next steps")
    st.caption("Ranked by impact, then confidence, then effort. Your decisions are recorded here only. This copilot can't change a campaign.")
    for rec in r["recommendations"]:
        recommendation(campaign, rec, facts)
    if st.session_state.get("log"):
        st.markdown("### Decision log")
        st.dataframe(pd.DataFrame(st.session_state["log"]), hide_index=True, width="stretch")
        st.caption("Cleared when you close or refresh the page.")


def search_page():
    st.subheader("Search the playbook")
    st.write("This part runs live. It finds the playbook sections closest in meaning to your question, or says that none fit.")
    q = st.text_input("Your question", placeholder="How much can I raise a budget without approval?", max_chars=300)
    if not q.strip():
        return
    try:
        hits = get_library().search(q)
    except Exception:
        st.error("The search model could not be loaded. Please try again in a minute.")
        return
    if not hits:
        st.info("No guidance found. The playbook doesn't seem to cover this question.")
        return
    for score, c in hits:
        with st.container(border=True):
            st.markdown(f"**{c['chunk_id']}: {c['section_title']}**")
            st.caption(f"{c['doc_title']} · Match score {score:.2f} (minimum {MIN_SCORE:.2f})")
            st.markdown(safe(c["text"]))


def about_page():
    st.subheader("How it works")
    st.markdown("""
1. **Code calculates every number** from the campaign data. The AI never does math.
2. **The search finds playbook sections** that match the situation, using a free embedding model.
3. **Claude explains the numbers** and drafts next steps, citing the playbook.
4. **Code checks each answer:** the format, the citations and that the AI typed no numbers.
5. **A person decides.** The copilot is read-only.
""")
    st.markdown("### What is live and what is not")
    st.markdown("""
- **Live:** the numbers, charts and playbook search.
- **Written in advance:** the four AI explanations and their suggestions. They were written by Claude in a chat, following this project's prompt rules, and saved so the demo is free to run.
""")
    st.markdown("### Search test")
    st.dataframe(pd.DataFrame({"Measure": ["Right section came first", "Right section in the top 3", "Correctly found nothing"],
                               "Word matching": ["6 of 8", "6 of 8", "0 of 2"], "This search": ["7 of 8", "8 of 8", "1 of 2"]}), hide_index=True)
    st.caption("A small test of 10 questions. One question it should have refused still returned a loosely related section.")
    st.markdown("### Limits")
    st.markdown("""
- The data and the policy rules are made up for this project. Results show how the prototype works, not real business impact.
- The playbooks were drafted with AI help from general marketing knowledge and have not been reviewed by a working marketer.
- A drop in one segment shows where to look. It does not prove the cause.
""")


st.title("Campaign copilot")
st.caption("Portfolio demo · Synthetic data · Read-only · AI answers were written in advance")
one, two, three = st.tabs(["Campaign diagnosis", "Playbook search", "How it works"])
with one:
    diagnosis_page()
with two:
    search_page()
with three:
    about_page()
