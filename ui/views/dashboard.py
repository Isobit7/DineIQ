"""Page 1 — Dashboard designed for 5-second business understanding."""

from __future__ import annotations

import math

import pandas as pd
import streamlit as st

from src.analytics.insights import explain_profitability, explain_regional_performance
from src.data.loader import LoadedRun
from src.features.engineering import compute_portfolio_summary
from src.services.export_service import export_filtered_csv_bytes, format_currency, format_pct
from src.utils.formatting import format_compact as _fmt_compact
from ui.charts import chart_theme, dashboard_charts
from ui.components.cards import (
    render_kpi_card,
    render_meaning_box,
    render_profitability_donut,
)
from ui.components.layouts import render_empty_filter_state, render_page_title
from ui.components.restaurant_table import render_restaurant_table
from ui.theme.labels import action_name


def _open_restaurant_details(branch_id: str) -> None:
    st.session_state["detail_origin"] = "Overview"
    st.session_state["selected_branch_id"] = str(branch_id)
    st.session_state["active_page"] = "Scorecard"


def _loss_filter():
    enabled = not st.session_state.get("only_losses", False)
    st.session_state["only_losses"] = enabled
    if enabled:
        st.session_state["prior_order"] = st.session_state.get("overview_sort_mode", "Highest growth score")
    st.session_state["overview_sort_mode"] = "Lowest net profit" if enabled else st.session_state.pop("prior_order", "Highest growth score")


def render(run: LoadedRun, filtered_df: pd.DataFrame) -> None:
    manifest = run.manifest
    currency = str(manifest.get("currency", "NZD"))
    curr_confirmed = bool(manifest.get("currency_confirmed", False))
    mode_tag = str(manifest.get("mode", "real")).lower()

    active_regions = st.session_state.get("filter_subregions") or []
    region_subtitle = ", ".join(active_regions) if active_regions else "Auckland"

    # Top header row: Dashboard + Auckland · 1,696 restaurants | Export CSV
    h_left, h_right = st.columns([3.8, 1.0], vertical_alignment="center")
    with h_left:
        render_page_title(
            title="Dashboard",
            subtitle=f"{region_subtitle} · {len(filtered_df):,} restaurants",
        )
    if filtered_df.empty:
        render_empty_filter_state("ov_empty_reset")
        return

    summary = compute_portfolio_summary(filtered_df)
    total_n = int(summary["count"])
    loss_n = int(summary["loss_making_count"])
    loss_pct = (loss_n / max(1, total_n)) * 100.0
    total_rev = float(summary["total_revenue"] or 0.0)
    total_prof = float(summary["total_profit"] or 0.0)
    pm = summary["portfolio_margin"]

    # 4 primary KPI cards
    with st.container(key="kpi_row"):
        k1, k2, k3, k4 = st.columns(4, gap="medium")
        with k1:
            render_kpi_card(
                "Total Revenue",
                _fmt_compact(total_rev, currency),
                icon="coins",
                tooltip=f"Combined monthly sales across {total_n:,} restaurants ({format_currency(total_rev, currency, curr_confirmed)}).",
            )
        with k2:
            render_kpi_card(
                "Net Profit",
                _fmt_compact(total_prof, currency),
                icon="bars_up",
                tone="neg" if total_prof < 0 else "default",
                tooltip=f"Money left after food, operating, app commission, and delivery costs ({format_currency(total_prof, currency, curr_confirmed)}).",
            )
        with k3:
            render_kpi_card(
                "Profit Margin",
                format_pct(pm, decimals=2),
                icon="percent",
                tone="neg" if (pm is not None and pm < 0) else "default",
                tooltip="Net profit divided by total revenue — higher means more profit kept per dollar sold.",
            )
        with k4:
            render_kpi_card(
                "Losing money",
                f"{loss_n:,}",
                icon="warning",
                tone="neg" if loss_n else "default",
                tooltip=f"{loss_pct:.1f}% of visible restaurants currently spend more than they earn overall.",
            )

    # Primary chart row: Regional Performance | Profit and loss
    with st.container(key="chart_row"):
        c_reg, c_pl = st.columns([1.28, 1.0], gap="medium")
        with c_reg:
            with st.container(border=True, key="dq_region"):
                rh, rs = st.columns([1.9, 1.0], vertical_alignment="center")
                with rh:
                    measure_cur = st.session_state.get("ov_regional_measure", "Revenue")
                    title_map = {
                        "Revenue": "Revenue by region",
                        "Net profit": "Net profit by region",
                        "Profit margin": "Profit margin by region",
                    }
                    st.markdown(
                        f'<div class="dq-card-title">{title_map.get(measure_cur, "Revenue by region")}</div>',
                        unsafe_allow_html=True,
                    )
                with rs:
                    measure = st.selectbox(
                        "Measure",
                        options=["Revenue", "Net profit", "Profit margin"],
                        key="ov_regional_measure",
                        label_visibility="collapsed",
                    )

                reg_rows = []
                for sub, grp in filtered_df.groupby("Subregion", sort=True):
                    rev = float(grp["total_revenue"].sum())
                    prof = float(grp["total_profit"].sum())
                    if measure == "Revenue":
                        val, fval = rev, _fmt_compact(rev, currency)
                    elif measure == "Net profit":
                        val, fval = prof, _fmt_compact(prof, currency)
                    else:
                        val = (prof / rev * 100.0) if rev > 0 else 0.0
                        fval = f"{val:.1f}%"
                    reg_rows.append((str(sub), val, fval))
                reg_rows.sort(key=lambda x: x[1], reverse=True)

                chart_theme.show(dashboard_charts.region(reg_rows))
                render_meaning_box(explain_regional_performance(reg_rows, measure=measure, currency=currency))

        with c_pl:
            with st.container(border=True, key="dq_profit"):
                with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
                    st.markdown('<div class="dq-card-title">Profit and loss</div>', unsafe_allow_html=True, width="content")
                    if loss_n or st.session_state.get("only_losses"):
                        st.button("Clear loss filter" if st.session_state.get("only_losses") else "View losses →",
                                  key="show_losses", type="tertiary", on_click=_loss_filter)
                render_profitability_donut(total_n, loss_n)
                render_meaning_box(explain_profitability(total_n, loss_n, total_profit=total_prof, currency=currency))

    # Bottom white Restaurants card with circular cuisine photos & clickable rows
    with st.container(border=True, key="dq_list"):
        th_l, th_r, sort_col, action_col = st.columns([1.2, 1.55, 1.25, 1.2], vertical_alignment="center")
        with th_l:
            st.markdown('<div class="dq-card-title" style="margin:0">Restaurants</div>', unsafe_allow_html=True)
        with th_r:
            query = st.text_input("Search restaurants", placeholder="Search name or ID", key="overview_search", label_visibility="collapsed")
        with sort_col:
            sort_mode = st.selectbox("Sort by", ["Highest growth score", "Highest revenue", "Lowest margin", "Lowest net profit"],
                                     key="overview_sort_mode", label_visibility="collapsed")
        with action_col:
            act_filter = st.multiselect("Next step", sorted(run.restaurants["action_code"].dropna().unique().tolist()),
                                        format_func=action_name, placeholder="All next steps", key="overview_action_filter", label_visibility="collapsed")
        table_source = filtered_df
        if st.session_state.get("only_losses"):
            table_source = table_source[table_source.total_profit < 0]
            st.button("Losing money only  ×", key="remove_losses", on_click=_loss_filter)
        if act_filter:
            table_source = table_source[table_source["action_code"].isin(act_filter)]
        if query.strip():
            q = query.strip().lower()
            table_source = table_source[
                table_source["RestaurantID"].astype(str).str.lower().str.contains(q, na=False, regex=False)
                | table_source["RestaurantName"].astype(str).str.lower().str.contains(q, na=False, regex=False)
            ]

        if sort_mode == "Lowest margin":
            table_source = table_source.sort_values(["margin", "RestaurantID"], ascending=[True, True], na_position="last")
        elif sort_mode == "Highest revenue":
            table_source = table_source.sort_values(["total_revenue", "RestaurantID"], ascending=[False, True])
        elif sort_mode == "Lowest net profit":
            table_source = table_source.sort_values(["total_profit", "RestaurantID"], ascending=[True, True])
        else:
            table_source = table_source.sort_values(["gpi", "RestaurantID"], ascending=[False, True], na_position="last")

        with h_right:
            def download(frame, label, suffix):
                st.download_button(label, data=lambda: export_filtered_csv_bytes(frame),
                    file_name=f"dineiq_{mode_tag}_{manifest['run_id']}_{suffix}.csv",
                    mime="text/csv", width="stretch", key=f"export_{suffix}", on_click="ignore")
            if len(table_source) == total_n:
                download(table_source, "Download CSV", "selection")
            else:
                with st.popover("Download CSV", width="stretch"):
                    if len(table_source):
                        download(table_source, f"Matching rows ({len(table_source):,})", "matches")
                    download(filtered_df, f"All selected restaurants ({total_n:,})", "selection")
        if table_source.empty:
            st.info("No matches. Try clearing the search or removing a filter.")
            if query or act_filter:
                st.button("Clear search and next step", on_click=st.session_state.update, args=({"overview_search":"","overview_action_filter":[]},))
            return
        sig = f"{tuple(table_source.RestaurantID)}|{len(table_source)}|{query.strip()}|{sort_mode}|{','.join(act_filter)}"
        if st.session_state.get("ov_tbl_sig") != sig:
            st.session_state["ov_tbl_sig"] = sig
            st.session_state["ov_tbl_page"] = 1

        show_all = st.session_state.get("ov_page_size", 6) == 50
        page_size = 50 if show_all else 6
        total_rows = len(table_source)
        total_pages = max(1, math.ceil(total_rows / page_size))
        cur_page = max(1, min(int(st.session_state.get("ov_tbl_page", 1)), total_pages))
        st.session_state["ov_tbl_page"] = cur_page

        start = (cur_page - 1) * page_size
        page_df = table_source.iloc[start : start + page_size]

        vc = run.restaurants["RestaurantName"].value_counts()
        dup_names = set(vc[vc > 1].index.astype(str).tolist())

        clicked_id = render_restaurant_table(
            page_df,
            key=f"dq_tbl_{cur_page}_{page_size}",
            duplicate_names=dup_names,
        )
        if clicked_id:
            _open_restaurant_details(clicked_id)
            st.rerun()

        if total_rows > 6:
            p1, p2, p3, p4 = st.container(key="dq_pager").columns([3, 1, 1, 1.3], vertical_alignment="center")
            p1.caption(f"{start+1}–{min(start+page_size,total_rows)} of {total_rows:,} restaurants")
            if total_pages > 1:
                p2.button("Previous", key="ov_pg_prev", disabled=cur_page<=1, width="stretch",
                          on_click=st.session_state.update, args=({"ov_tbl_page":cur_page-1},))
                p3.button("Next", key="ov_pg_next", disabled=cur_page>=total_pages, width="stretch",
                          on_click=st.session_state.update, args=({"ov_tbl_page":cur_page+1},))
            p4.selectbox("Rows per page", [6,50],key="ov_page_size",format_func=lambda n:f"{n} per page",
                         label_visibility="collapsed",on_change=st.session_state.update,args=({"ov_tbl_page":1},))

    with st.container(border=True,key="dqpanel_portfolio"):
        a,b=st.columns(2,gap="medium")
        with a:
            st.markdown("#### Growth score distribution")
            chart_theme.show(dashboard_charts.histogram(filtered_df))
        with b:
            st.markdown("#### Recommended next steps")
            st.markdown(dashboard_charts.actions(filtered_df),unsafe_allow_html=True)

    # Secondary portfolio views tucked cleanly away so primary Dashboard stays 5-second clear
    with st.expander("Performance by cuisine"):
        cui_rows = []
        for cui, grp in filtered_df.groupby("CuisineType", sort=True):
            crev = float(grp["total_revenue"].sum())
            cprof = float(grp["total_profit"].sum())
            cmarg = (cprof / crev * 100.0) if crev > 0 else 0.0
            cui_rows.append(
                {
                    "Cuisine": str(cui),
                    "Restaurants": f"{len(grp):,}",
                    f"Revenue ({currency})": _fmt_compact(crev, currency),
                    "Profit Margin": f"{cmarg:.1f}%",
                    "Median Growth Score": f"{float(grp['gpi'].median()):.0f}/100",
                }
            )
        st.dataframe(pd.DataFrame(cui_rows), width="stretch", hide_index=True)
        st.caption(
            f"Portfolio totals — Orders: {int(summary['total_orders']):,} · "
            f"Revenue: {format_currency(total_rev, currency, curr_confirmed)} · "
            f"Net profit: {format_currency(total_prof, currency, curr_confirmed)} · "
            f"Median Growth Score: {float(filtered_df['gpi'].median()):.1f}/100"
        )
