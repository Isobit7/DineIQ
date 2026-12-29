# Restaurant Growth Potential Modeling & Strategic Classification System

**Unified Mentor • SkyCity Auckland Restaurants & Bars | Implementation brief v1.0 | 26 December 2026**

## What the product does

A regional manager sees two branches with rising orders. One keeps a healthy margin. The other loses money on each platform order. The manager opens their scorecards, compares delivery costs and decides which branch warrants an expansion review and which needs a channel review first.

The application answers three distinct questions.

| Question | Output | How it is produced |
|---|---|---|
| Which branches operate similarly? | A descriptive group and peer profile | Unsupervised clustering |
| How prepared is this branch for growth? | A 0–100 Growth Potential Index (GPI) and five contributions | Transparent weighted indicators |
| What should someone investigate next? | One priority action, supporting numbers and a follow-up measure | Ordered decision rules |

A branch can belong to a high-demand group and still receive a hold recommendation. Group membership describes peers. A loss can override a strong score.

## Start here

Extract the pack into a dedicated repository such as C:\Projects\RestaurantGrowth. Open that folder in Antigravity. Give the agent the text in START_AGENT.md. Keep AGENTS.md at the repository root. The numbered documents inside docs cover product requirements, screens, architecture, data, analytics, verification and delivery in that order.

**Status** — The supplied project brief defines the scope. No dataset has been inspected. All thresholds, weights, minimum sample sizes and screen layouts are proposed implementation defaults. The included fictional branch is a test case. No business findings, trained model or live dashboard are included.

## How to judge the finished product

Pick one restaurant by ID. Trace its order totals back to the source, reproduce its score from the five contributions, and explain why its first action was selected. Apply a location filter. The visible comparison group should change while the restaurant’s original score stays fixed. Download the row and confirm it matches the screen.
