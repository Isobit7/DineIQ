# Coding agent rules

1. Read README.md and docs/01 through 07 before editing. User instructions and the supplied project brief govern scope. Use 04 for field meaning, 05 for calculations and 06 for checks. If they conflict, record the conflict and isolate the affected work. Never silently redefine a business metric.
2. Inspect existing work and preserve unrelated changes. Work inside this repository. Keep raw input read-only. Exclude raw data, private exports, secrets, environments and generated runs from Git. Never publish data, deploy publicly or push changes without authorization.
3. Keep calculations in tested Python modules. Streamlit, notebooks, reports and exports consume the same outputs. Never duplicate formulas in charts. Keep numeric precision until display. Use IDs for joins and names for display.
4. Separate observed fields, derived KPIs, policy choices and model outputs. Mark demo mode on every page and export. No fabricated findings, performance numbers, coordinates, historical trends or citations. Never silently fall back to demo data.
5. One versioned configuration controls thresholds, weights, transforms, seed and tolerances. Begin with policy.json. Reject unknown keys, negative weights or weights not summing to one. Record every material change, rationale and affected tests in DECISIONS.md.
6. Run tests after each milestone. Document commands, results, failures and unresolved issues. Never claim deployment after only a local run. Do not conceal poor clustering by changing labels or deleting awkward branches.
7. Use a dedicated Python environment, relative paths and pinned tested dependencies. Avoid an external AI service, database or separate API unless a demonstrated need is documented. Keep imports free of training and file writes.
