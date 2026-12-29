# 07 · Build sequence and submission

| Milestone | Deliverable | Exit check |
|---|---|---|
| 1 · Audit | Mapping, unit decisions, period and validation report | Account for every source row |
| 2 · Metrics | Tested feature functions and EDA tables | Reproduce the worked example and review unusual branches |
| 3 · Analytics | Candidate comparison, profiles, GPI and strategy outputs | Reproduce a run and inspect sensitivity |
| 4 · Product | Four Streamlit views and filtered export | Complete the main journey with keyboard and pointer |
| 5 · Release | Tested environment, analyst report, stakeholder brief and demonstration | Trace one ID and reconcile all headline figures |

## Commands the implementation should support

Run inside a clean project environment. These are target commands for the future application. The specification pack alone is not executable.

```bash
python -m pip install -r requirements.txt
python -m pytest -q
python -m src.build --input "data/raw/restaurants.csv" --policy policy.json
python -m streamlit run app.py
```

Replace the example filename with the actual supplied file. Record tested Python and dependency versions, input placement, build duration, first launch, rebuild steps and troubleshooting in the implementation README. Preserve this brief under docs when replacing the starting README.

## Submission contents

**Research paper** — Include abstract, decision question, dataset provenance and grain, audit table, EDA figures, feature definitions, PCA loadings, model comparison, cluster profiles, GPI sensitivity, representative branch walkthroughs, recommendations, limitations and verified references. Label sample sizes, axes, period and currency. Address weak results openly.

**Government executive summary** — Aim for one or two pages. State scope, period, excluded count and the decision supported. Present three measured findings with denominators, one regional comparison and two feasible actions with follow-up indicators. Avoid branch-level sensitive financial details. Do not generalize this portfolio to all Auckland restaurants.

**Streamlit release** — Provide reproducible source, tests, dependency pins, safe sample data, app instructions and a verified deployment URL only if deployment is authorized and tested. Confirm permission to expose business data before sharing. Keep reports and dashboard on the same run.

## Suggested two-minute walkthrough

Spend 20 seconds explaining the decision, 25 seconds filtering the portfolio, 25 seconds opening a cluster, 30 seconds explaining one score and its action, and 20 seconds comparing a peer and exporting the shortlist.

## Decisions still awaiting evidence

Confirm currency, sheet, period coverage, duplicate keys, costs, platform share denominators and availability of historical observations. Log decisions with evidence and date. Confirm that the optional expansion action fits the submission rubric. Record the final cohort size, selected model, actual group names and findings only after running the analysis.
