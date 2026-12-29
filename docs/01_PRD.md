# 01 · Product requirements

## People and decisions

- **Portfolio manager** filters the portfolio to shortlist branches for further review and exports a decision table.
- **Restaurant operator** checks why a score is low, compares a peer, and chooses one measurable operational change.
- **Analyst** audits exclusions, compares clustering methods and reproduces the release.
- **Government stakeholder** reads an aggregate summary of regional patterns, coverage and limitations without needing software.

## Release requirements

| ID | Required behaviour | Acceptance evidence |
|---|---|---|
| R1 | Ingest the supplied source and audit all 30 specified fields | Input count equals accepted plus quarantined plus documented duplicates and any prior-period rows |
| R2 | Explore demand, costs, geography, cuisine and channel performance | Labelled distributions, peer counts, correlation analysis and channel profit comparisons |
| R3 | Run PCA, K-Means and hierarchical clustering on eligible branches | Candidate metrics, component loadings, profiles and selection rationale |
| R4 | Assign each eligible branch a group, GPI and strategy | Unique branch-level export with reasons and component points |
| R5 | Show an interactive cluster map, radar and scorecards | Selecting an ID opens the same branch across views |
| R6 | Filter by subregion, cuisine and segment and compare across groups | Filter reset, comparison and empty-state checks pass |
| R7 | Explain growth drivers and risk overrides | Raw inputs, peer reference, score contributions and action trigger visible |
| R8 | Deliver Streamlit app, research paper and executive summary | All use the same verified run and disclose limitations |

**Proposed enhancements** include filtered CSV export and a methods page. DBSCAN is optional in the brief. A simulator, geographic map, authentication and live feeds are outside the first release. Live analytics means interactive exploration of the latest validated run. Do not promise automatic source refresh.

**Success** means every accepted branch has an accountable outcome, every excluded branch has a reason, and a reviewer can reproduce the analysis. There is no target share of expansion candidates or predetermined number of groups.
