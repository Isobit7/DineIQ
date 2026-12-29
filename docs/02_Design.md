# 02 · Streamlit interface design

## Main journey

Open Overview → choose a subregion → inspect the cluster map → open a branch → compare a peer → export the filtered shortlist. Keep recommendations beside their evidence. Use four navigation entries and put methodology in an expandable section.

| View | First visible content | Interaction and detail |
|---|---|---|
| Overview | Scope, accepted count, total revenue, portfolio margin, median GPI | Show strategy counts and a searchable table with name, ID, group, GPI and action. Sort by GPI descending then ID. Open by ID. |
| Clusters | PC1 vs PC2 scatter with explained variance on axes | Colour and symbol by group. Hover shows name, ID, margin, GPI and action. Provide an equivalent branch selector. Show group sizes and median differences below. |
| Scorecard | Name, location, group, GPI, priority action and trigger | Show a five-axis radar and an adjacent numeric table with input, component score, weight and points. Show channel profit and order mix beneath. Pin for comparison. |
| Compare | Two independently selected IDs, including cross-cluster pairs | Align values in rows. Show A minus B with units. Use percentage points for rates. Show actions and reasons side by side. Offer swap and clear. |

## Screen rules

- Sidebar holds navigation, three multi-select filters and Reset. Empty selection means all. Use OR within each filter and AND across filters. Keep selected IDs in session state. Clear invalid selections with a message. Comparison requires two distinct visible IDs.
- Keep one primary chart visible per section. Use white surfaces, dark navy text (#15283B), teal highlights (#00685F) and a pale grey canvas (#F4F7FA). Use text badges and symbols alongside colour. Avoid decorative gradients and redundant gauges.
- Radar axes run from 0 to 100 in policy order. Overlay the fixed reference cohort median as a dashed outline. Label axes with component names. The table provides exact values for keyboard and screen-reader users.
- Show reference population, visible count, excluded count, run ID and demo status. Format money to two decimals with confirmed currency, rates to one decimal percent and GPI to two decimals. Explain near-boundary rounding in the detail panel.
- On narrow screens stack cards and charts. Keep horizontal scrolling inside wide tables. Verify keyboard navigation, readable chart labels, visible focus and contrast. Never rely on hover alone.
- No matches → show Reset and suppress meaningless totals. Missing file → show setup instructions. Invalid schema → show missing fields and audit location. Model unavailable → show available KPIs and explain why groups are unavailable. Never draw arbitrary map points.
