"""Runs the test questions. The minimum score is chosen on TUNE questions only, then checked on the 10 real ones."""
from search import Library

TEST = [  # question, acceptable chunks (empty = should find nothing)
 ("ROAS dropped but spend stayed the same. What should I check first?", ["D1.1", "D1.2"]),
 ("Clicks are steady but conversions fell. Where should I look?", ["D1.5"]),
 ("CTR has fallen for three weeks on the same ad. What does that suggest?", ["D2.2", "D2.1"]),
 ("When should I move budget from one campaign to another?", ["D3.1"]),
 ("We aren't sure what caused the drop. What should we do next?", ["D4.1", "D1.8"]),
 ("How long should a test run before I decide?", ["D4.3"]),
 ('How is ROAS calculated, and when does it show "n/a"?', ["D5.4"]),
 ("How much can I raise a budget without approval?", ["D6.1"]),
 ("What is the average CTR in the travel industry?", []),
 ("What is the best time of day to post on TikTok?", []),
]
TUNE = [
 ("Our ads cost more to show than last month. Why?", True), ("Do I need permission to pause an ad?", True),
 ("Revenue is blank for a few days. Is the drop real?", True), ("Should I put more money into retargeting?", True),
 ("What does cost per click mean?", True), ("How do I set up a fair comparison of two ads?", True),
 ("How do I write a good email subject line?", False), ("What is a typical ROAS for fashion brands?", False),
 ("Which hashtags should I use on Instagram?", False), ("How do I hire a marketing manager?", False),
 ("What will our sales be next quarter?", False), ("How do I improve my Google search ranking?", False),
]

def main(lib):
    top = [(lib.search(q, -1, 1)[0][0], ok) for q, ok in TUNE]
    cuts = sorted(s for s, _ in top)
    options = [(a + b) / 2 for a, b in zip(cuts, cuts[1:])]
    cut = max(options, key=lambda c: sum((s >= c) == ok for s, ok in top))
    print(f"Minimum score {cut:.3f} gets {sum((s >= cut) == ok for s, ok in top)}/{len(top)} tuning questions right\n")
    first = top3 = none = 0
    for n, (q, want) in enumerate(TEST, 1):
        raw = lib.search(q, -1); got = [c["chunk_id"] for s, c in raw if s >= cut]
        if want:
            first += got[:1] != [] and got[0] in want; top3 += any(g in want for g in got)
        else:
            none += not got
        print(n, "want", want or "nothing", "| got", got or "nothing", "| scores", [round(s, 3) for s, _ in raw])
    print(f"\nRight chunk first {first}/8, right chunk in top 3 {top3}/8, correctly found nothing {none}/2")

if __name__ == "__main__":
    main(Library())
