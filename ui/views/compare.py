"""Page 4 — Clear, unit-safe restaurant comparison built for restaurant owners."""

from __future__ import annotations

import re
from html import escape

import pandas as pd
import streamlit as st

from src.analytics.filters import build_comparison_table, restaurant_options
from src.analytics.insights import key_comparison_differences
from src.data.loader import LoadedRun
from src.services.export_service import format_currency, format_gpi, format_pct
from ui.charts import chart_theme, comparison_charts
from ui.charts.comparison_charts import chart_comparison_channels
from ui.charts.restaurant_charts import chart_gpi_radar
from ui.components.cards import (
    action_badge_html,
    render_meaning_box,
    render_section_header,
)
from ui.components.cuisine_images import get_image_data_uri
from ui.components.layouts import render_empty_filter_state, render_page_title
from ui.theme.labels import METRICS, action_name


def render(run: LoadedRun, filtered_df: pd.DataFrame) -> None:
    manifest = run.manifest
    currency = str(manifest.get("currency", "NZD"))
    curr_confirmed = bool(manifest.get("currency_confirmed", False))
    cohort_medians = run.reference.get("component_medians", {})

    render_page_title(
        title="Compare",
        subtitle="Choose two restaurants to compare sales, costs and growth scores.",
    )

    if filtered_df.empty:
        render_empty_filter_state("cmp_empty_reset")
        return

    id_opts = filtered_df["RestaurantID"].astype(str).tolist()
    if len(id_opts) < 2:
        st.info("Select broader filters so at least two restaurants are visible to compare.")
        from ui.components.sidebar import reset_global_filters
        st.button("Clear filters", key="cmp_single_reset", on_click=reset_global_filters)
        return

    options = restaurant_options(filtered_df)

    cur_a = st.session_state.get("compare_a_id")
    cur_b = st.session_state.get("compare_b_id")
    if not cur_a or cur_a not in id_opts:
        cur_a = id_opts[0]
    if not cur_b or cur_b not in id_opts or cur_b == cur_a:
        cur_b = next((i for i in id_opts if i != cur_a), id_opts[1])

    def _swap_cb() -> None:
        a_v = st.session_state.get("compare_a_id", cur_a)
        b_v = st.session_state.get("compare_b_id", cur_b)
        st.session_state["compare_a_id"] = b_v
        st.session_state["compare_b_id"] = a_v
        st.session_state["cmp_select_a"] = b_v
        st.session_state["cmp_select_b"] = a_v

    if st.session_state.get("cmp_select_a") not in id_opts:
        st.session_state["cmp_select_a"] = cur_a
    if st.session_state.get("cmp_select_b") not in id_opts:
        st.session_state["cmp_select_b"] = cur_b

    c_a, c_b, c_sw = st.columns([2.4, 2.4, 1], vertical_alignment="bottom")
    with c_a:
        sel_a = st.selectbox("Restaurant A", options=id_opts, format_func=options.get, key="cmp_select_a")
    with c_b:
        sel_b = st.selectbox("Restaurant B", options=id_opts, format_func=options.get, key="cmp_select_b")
    with c_sw:
        st.button("Swap sides", width="stretch", key="cmp_swap_btn", on_click=_swap_cb)
    st.session_state["compare_a_id"] = sel_a
    st.session_state["compare_b_id"] = sel_b

    if sel_a == sel_b:
        st.warning("Choose two different restaurants to compare.")
        return

    ra, rb = (filtered_df.iloc[id_opts.index(i)].to_dict() for i in (sel_a, sel_b))
    name_a = str(ra["RestaurantName"])
    name_b = str(rb["RestaurantName"])

    if name_a == name_b:
        name_a += f" · {sel_a}"
        name_b += f" · {sel_b}"
        ra = {**ra, "RestaurantName": name_a}
        rb = {**rb, "RestaurantName": name_b}

    # Side-by-side compact restaurant identity cards
    col_a, col_b = st.columns(2, gap="medium")
    for col_obj, r, tag, bar_color in (
        (col_a, ra, "RESTAURANT A", "#FF513F"),
        (col_b, rb, "RESTAURANT B", "#1E1E22"),
    ):
        with col_obj:
            with st.container(border=True, key=f"dqpanel_comparison0_{tag}"):
                img_u = get_image_data_uri(r["RestaurantID"], r["CuisineType"])
                tp = float(r.get("total_profit", 0) or 0)
                mg = float(r.get("margin", 0) or 0)
                st.markdown(
                    f'<div style="border-top:3px solid {bar_color};padding-top:0.75rem;">'
                    '<div style="display:flex;align-items:center;justify-content:space-between;gap:0.75rem;flex-wrap:wrap;">'
                    '<div style="display:flex;align-items:center;gap:0.85rem;min-width:0;">'
                    f'<img class="dq-avatar-md" src="{img_u}" alt="{r["CuisineType"]}" />'
                    '<div style="min-width:0;">'
                    f'<div style="font-size:11px;font-weight:700;color:{bar_color};letter-spacing:0.06em;">{tag} · ID {r["RestaurantID"]}</div>'
                    f'<div style="font-size:19px;font-weight:700;color:#151518;line-height:1.2;">{r["RestaurantName"]}</div>'
                    f'<div style="font-size:13px;color:#55565C;">{r["CuisineType"]} · {r["Subregion"]} · {r["Segment"]}</div>'
                    '</div></div>'
                    f'{action_badge_html(str(r.get("action_code", "")))}'
                    '</div>'
                    f'<div style="display:flex;gap:1.4rem;flex-wrap:wrap;margin:0.8rem 0 0.1rem 0;padding-top:0.6rem;border-top:1px solid #ECEDF0;">'
                    f'<div><div style="font-size:12px;color:#55565C;">Growth Score</div><div style="font-size:24px;font-weight:800;color:#151518;">{format_gpi(r.get("gpi"))}<span style="font-size:13px;color:#71717A;">/100</span></div></div>'
                    f'<div><div style="font-size:12px;color:#55565C;">Net Profit</div><div style="font-size:18px;font-weight:700;color:{"#C93636" if tp<0 else "#16804B"};margin-top:4px;">{format_currency(tp, currency, curr_confirmed)}</div></div>'
                    f'<div><div style="font-size:12px;color:#55565C;">Profit Margin</div><div style="font-size:18px;font-weight:700;color:{"#C93636" if mg<0 else "#151518"};margin-top:4px;">{format_pct(mg, 1)}</div></div>'
                    '</div></div>',
                    unsafe_allow_html=True,
                )

    # Key differences card (max 3 most meaningful differences)
    with st.container(border=True, key="dqpanel_comparison1"):
        render_section_header("Key differences")
        diffs = key_comparison_differences(ra, rb, currency=currency)
        def highlight(text):
            return re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escape(str(text)))
        st.markdown('<div class="dq-diffs">' + "".join(
            f'<div>{highlight(d)}</div>' for d in diffs
        ) + '</div>', unsafe_allow_html=True)


    # Primary comparison row: Simple table | Aligned paired bars (unit-safe!)
    b_col, t_col = st.tabs(["Charts", "Table"])
    with t_col:
        with st.container(border=True, key="dqpanel_comparison2"):
            render_section_header("Restaurant comparison", "Exact values for each restaurant.")
            simple_rows = [
                (f"Revenue ({currency})", format_currency(ra["total_revenue"], currency, True), format_currency(rb["total_revenue"], currency, True)),
                (f"Net Profit ({currency})", format_currency(ra["total_profit"], currency, True), format_currency(rb["total_profit"], currency, True)),
                ("Profit Margin", format_pct(ra["margin"], 1), format_pct(rb["margin"], 1)),
                ("Monthly Orders", f"{int(round(float(ra['orders']))):,}", f"{int(round(float(rb['orders']))):,}"),
                ("Growth Score", f"{format_gpi(ra['gpi'])}/100", f"{format_gpi(rb['gpi'])}/100"),
                ("Cost Control Score", f"{float(ra['comp_cost']):.0f}/100", f"{float(rb['comp_cost']):.0f}/100"),
                ("App share of all orders", format_pct(ra["agg_all"], 0) + " of orders", format_pct(rb["agg_all"], 0) + " of orders"),
                ("Recommended Action", action_name(ra.get("action_code")), action_name(rb.get("action_code"))),
            ]
            st.dataframe(pd.DataFrame(simple_rows, columns=["Metric", f"A: {name_a}", f"B: {name_b}"]), width="stretch", hide_index=True)

    with b_col:
        with st.container(border=True, key="dqpanel_comparison3"):
            render_section_header("Growth drivers", "Compare each score out of 100. A longer line means a larger difference.")
            chart_theme.show(comparison_charts.gaps(ra,rb))
        render_section_header("Revenue and profit", f"Monthly totals in {currency}. Negative values show losses.")
        chart_theme.show(chart_theme.columns([(label,[r["total_revenue"],r["total_profit"]]) for label,r in [("A",ra),("B",rb)]],["Revenue","Net profit"]))
        comp_a = {k: float(ra.get(f"comp_{k}", 0.0) or 0.0) for k in ("growth", "cost", "quality", "balance", "logistics")}
        comp_b = {k: float(rb.get(f"comp_{k}", 0.0) or 0.0) for k in ("growth", "cost", "quality", "balance", "logistics")}
        lbl_a = f"A: {name_a[:16]}"
        lbl_b = f"B: {name_b[:16]}"

        ch1, ch2 = st.columns(2, gap="medium")
        with ch1:
            st.plotly_chart(
                chart_gpi_radar(comp_a, cohort_medians, branch_label=lbl_a, compare_components=comp_b, compare_label=lbl_b, height=355),
                width="stretch",
                theme=None,
            )
            render_meaning_box("Wider shape means stronger performance across more areas. Dashed line is the typical (median) restaurant.")
        with ch2:
            st.plotly_chart(
                chart_comparison_channels(ra, rb, label_a=lbl_a, label_b=lbl_b, currency=currency),
                width="stretch",
                theme=None,
            )
            render_meaning_box("Taller bars earn more profit on that ordering channel; bars below 0 show a loss.")

    with st.expander("Detailed comparison"):
        render_section_header("Full metric breakdown (A − B)", "Rate differences are shown in percentage points (pp).")
        cmp_df = build_comparison_table(ra, rb, currency=currency)
        cmp_df["Metric"] = cmp_df["Metric"].map(lambda m: METRICS.get(m, m))
        act_row = pd.DataFrame(
            [{"Metric": "Recommended Action", "Branch A": action_name(ra.get("action_code")), "Branch B": action_name(rb.get("action_code")), "A − B": "—"}]
        )
        out_df = pd.concat([act_row, cmp_df[["Metric", "Branch A", "Branch B", "A − B"]]], ignore_index=True)
        st.dataframe(out_df, width="stretch", hide_index=True, height=440)
