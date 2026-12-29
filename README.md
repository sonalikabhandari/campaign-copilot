# Campaign copilot

An AI copilot that explains why a marketing campaign's performance changed and suggests what to do next. Product management portfolio project by Sonalika Bhandari.

**All data is synthetic, and the copilot is read-only.**

## What it does

- Compares the last 14 days with the 14 days before and shows where a change came from
- Suggests up to three next steps, each linked to numbers and a playbook section
- Says so when data is missing or there is too little of it, instead of guessing
- Searches a small marketing playbook by meaning

## How it works

1. `metrics.py` calculates every number. The AI never does math.
2. `search.py` finds matching playbook sections with a free embedding model (bge-small-en-v1.5).
3. `saved_answers.json` holds the explanations and suggestions, written in advance by Claude so the demo costs nothing to run.
4. `check_answers.py` checks each answer: format, evidence, citations and no numbers typed by the AI.
5. `streamlit_app.py` shows it all and records the user's decisions.

`investigate.py` runs the full designed workflow from a typed question, including what happens when a step fails. The online app uses a simpler version, where you pick a campaign from a list. `test_workflow.py` has 26 checks for it, using saved answers and simulated AI failures rather than live AI.

`test_injection.py` tests safety: what happens if a playbook or campaign name hides bad instructions. The code blocks 11 of 12 planned cases but missed 6 of 6 new wordings, so the main protection is that no tool can change a campaign. `real_ai_trials.json` holds four real Claude answers to prompts with hidden instructions.

## Results

On a 10-question test, the search found the right section in its top 3 for all 8 questions the playbook covers. It correctly found nothing for 1 of the 2 it doesn't cover. This is a small test, and `run_test.py` reproduces it.

## Limits

The data and policy rules are made up, the playbooks have not been reviewed by a working marketer, and the AI answers are not generated live.

## Run it yourself

```
pip install -r requirements.txt
streamlit run streamlit_app.py
```
