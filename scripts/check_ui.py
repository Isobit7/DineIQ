"""UI smoke check across all four DineIQ pages and interactive controls."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"
a = AppTest.from_file(str(APP_PATH), default_timeout=45).run()


def check(name: str) -> None:
    assert not a.exception, a.exception
    assert all(getattr(w, "label", "") != "How it works" for w in a.sidebar.get("popover"))
    print(f"{name} passed", flush=True)


check("dashboard")

# Filter by CBD and confirm dynamic subtitle & plain-English explanation update
a.multiselect(key="filter_subregions").select("CBD").run()
check("region")
all_md = "\n".join(m.value for m in a.markdown)
assert "410 restaurants" in all_md, "Expected '410 restaurants' in filtered Dashboard subtitle"
assert "Only CBD is selected" in all_md, "Expected dynamic regional explanation for CBD"

# Reset filters
a.button(key="sidebar_reset_btn").click().run()
all_md = "\n".join(m.value for m in a.markdown)
assert "1,696 restaurants" in all_md, "Expected '1,696 restaurants' after reset"
check("reset")

a.button(key="show_losses").click().run()
assert any("of 408 restaurants" in c.value for c in a.caption)
check("loss list")
a.button(key="ov_pg_next").click().run()
assert any("7–12 of 408" in c.value for c in a.caption)
check("pagination")
a.button(key="remove_losses").click().run()
assert any("1–6 of 1,696" in c.value for c in a.caption)
check("restore results")

# Literal regex search safety
a.text_input(key="overview_search").set_value("[").run()
check("literal search")

# Valid search by ID
a.text_input(key="overview_search").set_value("26053").run()
check("id search")
a.text_input(key="overview_search").set_value("").run()

# Switch to Restaurant groups
a.button(key="nav_btn_Clusters").click().run()
check("groups")

# Open Restaurant details via View details button
a.button(key="cluster_open_scorecard").click().run()
check("detail")

# Scenario planner slider (+10% AOV)
a.slider(key="sim_aov_pct_26053").set_value(10.0).run()
check("simulation")
sc_md = "\n".join(m.value for m in a.markdown)
assert "What this means" in sc_md, "Expected What this means explanation on Restaurant details"

# Switch to Compare & test Swap
a.button(key="sc_go_compare").click().run()
check("compare")
x = a.selectbox(key="cmp_select_a").value
a.button(key="cmp_swap_btn").click().run()
assert x == a.selectbox(key="cmp_select_b").value
check("swap")
