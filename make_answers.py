"""Builds saved_answers.json: retrieves playbook sections for each campaign and stores the answers written by Claude."""
import json
from search import Library

R = dict
CAMPAIGNS = {
 "CMP_001": R(
  queries=["Clicks are steady but conversions fell on mobile while desktop is steady", "How do I set up a fair test of a new page?"],
  diagnosis=R(status="ok",
   summary="Return on ad spend fell as fewer clicks turned into conversions, and almost all of that happened on mobile.",
   drivers=[R(rank=1, dimension="device", segment="Mobile", metric="conversions",
     description="Mobile is the likely contributor. Its conversion rate roughly halved while desktop held steady. Click rate, ad cost and order value barely moved, so the problem is probably after the click.",
     evidence_ids=["E20", "E16", "E21", "E3", "E6"], confidence="High", evidence_type="Measured")],
   conflicts=[], missing_data=["The data has no page speed, checkout or website change information, so it can't show what went wrong on mobile."]),
  recommendations=R(status="ok", missing_data=[], recommendations=[
   R(rank=1, driver_rank=1, action_type="get_more_data", action="Test the mobile page and checkout on a real phone, and ask what changed on the site when the drop began.",
     rationale="The drop is limited to mobile and starts after the click. The playbook says to look at the page and checkout before changing the campaign.",
     evidence_ids=["E20", "E16"], guidance_ids=["D1.5"], impact_direction=R(metric="conversions", direction="up"), impact="High", effort="Low", confidence="High",
     caveats=["Do not raise the budget until the mobile conversion rate recovers."], risks=["If nothing is wrong with the page, the cause may be tracking or traffic quality."], tag="Suggested"),
   R(rank=2, driver_rank=1, action_type="launch_test", action="If a problem is found, test the fixed mobile page against the current one before rolling it out.",
     rationale="A fair test shows whether the fix brings conversions back, instead of assuming it did.",
     evidence_ids=["E19", "E20"], guidance_ids=["D4.2"], impact_direction=R(metric="ROAS", direction="up"), impact="High", effort="Medium", confidence="High",
     caveats=["If checkout is clearly broken, fix it right away and skip the test."], risks=["Mobile keeps underperforming while the test runs."], tag="Suggested")])),
 "CMP_012": R(
  queries=["Spend moved from Retargeting to Prospecting and overall ROAS dropped", "Do I need approval to move budget between audiences?"],
  diagnosis=R(status="ok",
   summary="Return on ad spend fell after a large share of spend moved from Retargeting to Prospecting, which earns less. That explains part of the drop, not all of it.",
   drivers=[
    R(rank=1, dimension="audience", segment="Prospecting", metric="spend",
     description="The move toward Prospecting is a likely contributor, because Prospecting has the lower return and now takes most of the spend. Retargeting's own return held steady.",
     evidence_ids=["E10", "E14", "E7", "E11"], confidence="Medium", evidence_type="Measured"),
    R(rank=2, dimension="audience", segment="Prospecting", metric="conversions",
     description="Prospecting also became less efficient as its spend grew. Its conversion rate fell while its click rate stayed flat.",
     evidence_ids=["E8", "E9"], confidence="Medium", evidence_type="Measured")],
   conflicts=["Desktop fell much more than mobile, which an audience shift alone does not explain."],
   missing_data=["The data does not say whether the audience shift was planned."]),
  recommendations=R(status="ok", missing_data=[], recommendations=[
   R(rank=1, driver_rank=1, action_type="get_more_data", action="Ask whether the move toward Prospecting was planned.",
     rationale="Some teams accept a lower return from Prospecting in order to reach new people. If this was the plan, the drop may be an expected cost of growth.",
     evidence_ids=["E10", "E14"], guidance_ids=["D1.7"], impact_direction=R(metric="ROAS", direction="unclear"), impact="Medium", effort="Low", confidence="Medium",
     caveats=[], risks=["Reversing a planned move would slow growth."], tag="Suggested"),
   R(rank=2, driver_rank=1, action_type="reallocate_budget", action="If it was not planned, move part of the spend back to Retargeting in small steps, and check the result after each one.",
     rationale="Retargeting kept its higher return, but it reaches a limited group, so small steps are safer than a full reversal.",
     evidence_ids=["E7", "E11"], guidance_ids=["D3.4", "D6.2"], impact_direction=R(metric="ROAS", direction="up"), impact="Medium", effort="Medium", confidence="Medium",
     caveats=["The usual budget limits apply to the audience that receives the money. Larger steps need the growth lead's approval."], risks=["Too much spend on Retargeting can tire out a small audience and raise costs."], tag="Suggested")])),
 "CMP_008": R(
  queries=["Revenue is blank on some days that still have conversions. Is the drop real?"],
  diagnosis=R(status="no_meaningful_change",
   summary="The apparent drop is not real. Revenue was not recorded for a few days. With those days left out, return on ad spend is about the same as before.",
   drivers=[], conflicts=[], missing_data=["Revenue is missing on the days listed in the data warning, although conversions were recorded."]),
  recommendations=R(status="insufficient_data", missing_data=["Revenue for the missing days"], recommendations=[
   R(rank=1, driver_rank=0, action_type="get_more_data", action="Ask the person who owns tracking to recover the missing revenue, then run this check again.",
     rationale="Conversions were recorded on those days but revenue was not, which the playbook lists as a sign of a data problem.",
     evidence_ids=["E1", "E31"], guidance_ids=["D1.2"], impact_direction=R(metric="ROAS", direction="unclear"), impact="Medium", effort="Low", confidence="High",
     caveats=["Do not pause ads or move budget because of this drop."], risks=["If tracking is still broken, future reports will be wrong too."], tag="Suggested")])),
 "CMP_009": R(
  queries=["The campaign has only a few days of data. Should I act or wait?"],
  diagnosis=R(status="insufficient_data",
   summary="This campaign is too new to diagnose. There is no earlier period to compare it with, so any explanation would be a guess.",
   drivers=[], conflicts=[], missing_data=["An earlier period to compare with"]),
  recommendations=R(status="insufficient_data", missing_data=["Enough days of data for two full periods"], recommendations=[
   R(rank=1, driver_rank=0, action_type="get_more_data", action="Leave the campaign as it is and check again once it has enough data.",
     rationale="The playbook advises against changing a campaign or moving budget on only a few days of data.",
     evidence_ids=["E1"], guidance_ids=["D3.2"], impact_direction=R(metric="ROAS", direction="unclear"), impact="Low", effort="Low", confidence="High",
     caveats=["Keep checking for obvious problems, such as ads that aren't running."], risks=["A real problem could go unnoticed for longer."], tag="Suggested")])),
}

if __name__ == "__main__":
    lib = Library()
    for name, c in CAMPAIGNS.items():
        c["retrieved"] = list(dict.fromkeys(ch["chunk_id"] for q in c["queries"] for _, ch in lib.search(q)))
        print(name, c["retrieved"])
    json.dump({"written_by": "Claude", "written_on": "2026-12-28", "campaigns": CAMPAIGNS}, open("saved_answers.json", "w"), indent=2)
