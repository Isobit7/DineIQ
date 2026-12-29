"""Page 3 — Restaurant details designed like a clear, plain-English restaurant performance report."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.analytics.filters import restaurant_options
from src.analytics.insights import (
    build_channel_rows,
    build_strengths_and_attention,
    explain_channel_performance,
    explain_component_score,
    explain_growth_score,
    explain_peer_comparison,
    explain_scenario_changes,
    group_display_name,
)
from src.analytics.recommendations import recommend, simulate_what_if
from src.data.loader import LoadedRun
from src.features.engineering import compute_peer_benchmarks
from src.services.export_service import (
    build_scorecard_json,
    build_scorecard_markdown,
    format_currency,
    format_gpi,
    format_pct,
)
from src.utils.formatting import format_compact as _fmt_compact
from ui.charts import chart_theme, restaurant_charts
from ui.charts.restaurant_charts import chart_channel_breakdown, chart_channel_profit_zero_line, chart_gpi_radar
from ui.components.cards import (
    action_badge_html,
    render_kpi_card,
    render_meaning_box,
    render_paired_bars,
    render_progress_bars,
    render_section_header,
    render_status_pill,
)
from ui.components.cuisine_images import get_image_data_uri
from ui.components.layouts import render_empty_filter_state, render_page_title
from ui.theme.labels import ACTION_HINTS, COMPONENT_LABELS, action_name


def _go_compare(branch_id: str) -> None:
    st.session_state["compare_a_id"] = str(branch_id)
    st.session_state["cmp_select_a"] = str(branch_id)
    st.session_state["active_page"] = "Compare"


def _friendly_why(rec: dict, row: dict) -> str:
    """Return owner-friendly plain-English reason without raw rule codes (raw codes live in the expander)."""
    code = str(rec.get("action_code", ""))
    gpi = float(row.get("gpi", 0) or 0)
    mg = float(row.get("margin", 0) or 0) * 100.0
    gr = float(row.get("growth_rate", 0) or 0) * 100.0
    agg = float(row.get("agg_all", 0) or 0) * 100.0
    cost_b = float(row.get("cost_burden", 0) or 0) * 100.0
    if code == "REVIEW_EXPANSION":
        return f"Strong Growth Score ({gpi:.0f}/100), healthy profit margin ({mg:.1f}%), and positive regional demand ({gr:+.1f}%). Double-check capacity before committing to growth."
    if code == "HOLD":
        parts = []
        if mg < 0:
            parts.append(f"currently losing money ({mg:.1f}% margin)")
        if cost_b >= 80:
            parts.append(f"high food & operating costs ({cost_b:.1f}% of sales)")
        if gr < 0:
            parts.append(f"negative regional demand factor ({gr:+.1f}%)")
        reason_txt = ", ".join(parts) if parts else "financial risk indicators need attention first"
        return f"Pause expansion because this restaurant has {reason_txt}."
    if code == "REBALANCE":
        return f"Delivery app dependency ({agg:.0f}% of orders) or a loss-making delivery channel is reducing net profit ({mg:.1f}% margin)."
    return f"Overall position is steady ({mg:.1f}% margin, Growth Score {gpi:.0f}/100), with room to lift profit by tuning costs and pricing."


def render(run: LoadedRun, filtered_df: pd.DataFrame) -> None:
    manifest = run.manifest
    policy = manifest.get("policy", {})
    currency = str(manifest.get("currency", "NZD"))
    curr_confirmed = bool(manifest.get("currency_confirmed", False))
    cohort_medians = run.reference.get("component_medians", {})

    origin = st.session_state.get("detail_origin")
    if origin in ("Overview", "Clusters"):
        st.button("← Back to results", key="back_results", type="tertiary",
                  on_click=st.session_state.update, args=({"active_page": origin},))
    render_page_title(
        title="Restaurant details",
        subtitle="See what drives profit and where to improve.",
    )

    if filtered_df.empty:
        render_empty_filter_state("sc_empty_reset")
        return

    id_opts = filtered_df["RestaurantID"].astype(str).tolist()
    prev_sel = st.session_state.get("selected_branch_id")
    if prev_sel and prev_sel not in id_opts:
        st.info(f"Restaurant {prev_sel} is hidden by current filters; showing {id_opts[0]}.")
        st.session_state["selected_branch_id"] = id_opts[0]
    default_idx = id_opts.index(st.session_state["selected_branch_id"]) if st.session_state.get("selected_branch_id") in id_opts else 0

    options = restaurant_options(filtered_df)

    c_pick, c_cmp, c_md = st.columns([3, 1, 1], vertical_alignment="center")
    with c_pick:
        selected_id = st.selectbox(
            "Select restaurant",
            options=id_opts,
            index=default_idx,
            format_func=options.get,
            key="scorecard_branch_selector",
            label_visibility="collapsed",
        )
        st.session_state["selected_branch_id"] = selected_id

    row = filtered_df.iloc[id_opts.index(selected_id)].to_dict()
    rec = recommend(row, policy)

    with c_cmp:
        st.button("Compare →", type="primary", width="stretch", key="sc_go_compare", on_click=_go_compare, args=(selected_id,))
    with c_md, st.popover("Download", width="stretch"):
        st.download_button(
            "Restaurant report (.md)",
            data=build_scorecard_markdown(row, manifest).encode("utf-8"),
            file_name=f"dineiq_restaurant_{selected_id}.md",
            mime="text/markdown",
            width="stretch",
            key="sc_dl_md",
        )

        st.download_button(
            "Data (.json)",
            data=build_scorecard_json(row, manifest),
            file_name=f"dineiq_restaurant_{selected_id}.json",
            mime="application/json",
            width="stretch",
            key="sc_dl_json",
        )

    # Profile header card with large circular cuisine photograph
    img_uri = get_image_data_uri(selected_id, row.get("CuisineType"))
    act_code = str(row.get("action_code", rec["action_code"]))
    badge_html = action_badge_html(act_code)
    grp_label = group_display_name(str(row.get("cluster_label", ""))) if pd.notna(row.get("cluster_id")) else "Ungrouped"
    with st.container(border=True, key="dqpanel_scorecard0"):
        st.markdown(
            f'<div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:1.1rem;">'
            f'<div style="display:flex;align-items:center;gap:1.15rem;min-width:0;">'
            f'<img class="dq-avatar-lg" src="{img_uri}" alt="{row["CuisineType"]}" />'
            f'<div style="min-width:0;">'
            f'<div style="font-size:24px;font-weight:800;color:#151518;letter-spacing:-0.025em;line-height:1.2;">{row["RestaurantName"]}</div>'
            f'<div style="font-size:14px;color:#55565C;margin-top:0.2rem;">{row["CuisineType"]} · {row["Subregion"]} · {row["Segment"]} · ID {row["RestaurantID"]} · {grp_label}</div>'
            f'<div style="margin-top:0.45rem;">{badge_html}</div>'
            f'</div></div>'
            f'<div class="dq-hero-score">{restaurant_charts.gauge(row.get("gpi"))}'
            f'<div style="font-size:12.5px;color:#55565C;font-weight:500;">Growth Score</div>'
            f'<div style="font-size:38px;font-weight:800;color:#151518;letter-spacing:-0.03em;line-height:1.05;font-variant-numeric:tabular-nums;">{format_gpi(row.get("gpi"))}<span style="font-size:17px;color:#71717A;font-weight:600;"> / 100</span></div>'
            f'</div></div>',
            unsafe_allow_html=True,
        )

    if rec.get("risk_override"):
        st.markdown(
            f'<div class="dq-override-box"><strong>Important risk check:</strong> {_friendly_why(rec, row)}</div>',
            unsafe_allow_html=True,
        )

    # 4 simple financial summary KPI cards
    with st.container(key="kpi_row"):
        k1, k2, k3, k4 = st.columns(4, gap="medium")
        with k1:
            render_kpi_card("Revenue", _fmt_compact(float(row["total_revenue"]), currency), icon="coins", tooltip=f"Total monthly sales: {format_currency(row['total_revenue'], currency, curr_confirmed)}")
        with k2:
            tp = float(row["total_profit"])
            render_kpi_card("Net Profit", _fmt_compact(tp, currency), icon="bars_up", tone="neg" if tp < 0 else "default", tooltip=f"Monthly net profit: {format_currency(tp, currency, curr_confirmed)}")
        with k3:
            mg = float(row["margin"])
            render_kpi_card("Profit Margin", format_pct(mg, 1), icon="percent", tone="neg" if mg < 0 else "default", tooltip="Percentage of revenue kept as net profit.")
        with k4:
            render_kpi_card("Monthly Orders", f"{int(round(float(row['orders']))):,}", icon="store", tooltip="Total orders across in-store, Uber Eats, DoorDash, and self-delivery.")

    # Primary row: Growth Score Breakdown (5 horizontal bars) | Recommended Action
    left, right = st.columns([1.22, 1.0], gap="medium")
    with left:
        with st.container(border=True, key="dqpanel_scorecard1"):
            st.markdown('<div class="dq-card-title">Growth Score breakdown</div>', unsafe_allow_html=True)
            st.markdown('<div class="dq-card-sub">Five areas on a 0–100 scale compared with all restaurants.</div>', unsafe_allow_html=True)
            comp_keys = ("growth", "cost", "quality", "balance", "logistics")
            comp_vals = [float(row.get(f"comp_{k}", 0.0) or 0.0) for k in comp_keys]
            comp_hints = [explain_component_score(k, v, cohort_medians.get(k)) for k, v in zip(comp_keys, comp_vals)]
            chart_theme.show(chart_gpi_radar(dict(zip(comp_keys,comp_vals)),cohort_medians,branch_label="Restaurant",height=325))
            render_meaning_box(explain_growth_score(row, cohort_medians))

    with right:
        with st.container(border=True, key="dqpanel_scorecard2"):
            st.markdown('<div class="dq-card-title">Next step</div>', unsafe_allow_html=True)
            act_meaning = ACTION_HINTS.get(act_code, "")
            st.markdown(
                f'<div style="margin:0.35rem 0 0.25rem 0;">{action_badge_html(act_code)}</div>'
                f'<div style="font-size:13px;color:#55565C;margin-bottom:0.65rem;">{act_meaning}</div>'
                f'<div style="font-size:14px;color:#151518;margin-bottom:0.75rem;"><strong>Why:</strong> {_friendly_why(rec, row)}</div>'
                '<div style="font-size:13px;font-weight:700;color:#151518;margin-bottom:0.25rem;">Suggested actions</div>'
                '<ul class="dq-list-clean">'
                + "".join(f"<li>{a}</li>" for a in rec["suggested_actions"])
                + "</ul>"
                f'<div style="font-size:13px;color:#16804B;font-weight:600;margin-top:0.55rem;">Track next: {rec["next_measure"]}</div>',
                unsafe_allow_html=True,
            )
            with st.expander("Show supporting data"):
                st.caption(f"Reason: {rec['reason']}")
                st.caption(f"Evidence: {rec['evidence']}")
                if rec.get("risk_override"):
                    st.caption("A risk check took priority over the growth score.")
    with st.container(border=True,key="dqpanel_money"):
        sales,mix=st.columns([1.45,1],gap="medium")
        with sales:
            render_section_header("From sales to profit", f"Estimated costs in {currency}. Other reconciles estimates with reported profit.")
            chart_theme.show(restaurant_charts.waterfall(row))
        with mix:
            render_section_header("Where orders come from","Share of monthly orders by channel.")
            if row["orders"]>0:
                chart_theme.show(restaurant_charts.channels(build_channel_rows(row)))
            else:
                st.caption("No orders recorded.")

    # Channel Performance with bold zero-baseline profit chart & clean breakdown table
    ch_rows = build_channel_rows(row)
    with st.container(border=True, key="dqpanel_scorecard3"):
        render_section_header("Sales channel performance", "Compare orders, sales, and net profit across every ordering channel.")
        ch_l, ch_r = st.columns([1.05, 1.15], gap="medium")
        with ch_l:
            st.plotly_chart(chart_channel_profit_zero_line(ch_rows, currency=currency), width="stretch", theme=None)
        with ch_r:
            tbody = []
            for cr in ch_rows:
                m_txt = f"{cr['margin']*100:.1f}%" if cr["margin"] is not None else "—"
                p_col = "#C93636" if cr["profit"] < 0 else ("#16804B" if cr["profit"] > 0 else "#55565C")
                tbody.append(
                    f'<tr><td><strong>{cr["channel"]}</strong></td>'
                    f'<td data-label="Orders" class="num">{cr["orders"]:,}</td>'
                    f'<td data-label="Revenue" class="num">{format_currency(cr["revenue"], currency, True)}</td>'
                    f'<td data-label="Net profit" class="num" style="color:{p_col};font-weight:600;">{format_currency(cr["profit"], currency, True)}</td>'
                    f'<td data-label="Margin" class="num">{m_txt}</td>'
                    f'<td>{render_status_pill(cr["status"])}</td></tr>'
                )
            st.markdown(
                '<div class="dq-ch-wrap"><table class="dq-ch-table"><thead><tr>'
                '<th>Channel</th><th class="num">Orders</th><th class="num">Revenue</th><th class="num">Net profit</th><th class="num">Margin</th><th>Status</th>'
                '</tr></thead><tbody>' + "".join(tbody) + '</tbody></table></div>',
                unsafe_allow_html=True,
            )
        render_meaning_box(explain_channel_performance(row, currency=currency))

    # Clearly separated Strengths & Areas needing attention (max 3 points each)
    strengths, attention = build_strengths_and_attention(row, cohort_medians=cohort_medians, currency=currency)
    s_col, a_col = st.columns(2, gap="medium")
    with s_col:
        with st.container(border=True, key="dqpanel_scorecard4"):
            st.markdown('<div class="dq-card-title" style="color:#11663B;">What’s working well</div>', unsafe_allow_html=True)
            st.markdown('<ul class="dq-list-clean">' + "".join(f"<li>{x}</li>" for x in strengths) + '</ul>', unsafe_allow_html=True)
    with a_col:
        with st.container(border=True, key="dqpanel_scorecard5"):
            st.markdown('<div class="dq-card-title" style="color:#AC3027;">What needs attention</div>', unsafe_allow_html=True)
            st.markdown('<ul class="dq-list-clean">' + "".join(f"<li>{x}</li>" for x in attention) + '</ul>', unsafe_allow_html=True)

    # Required radar chart & score weights cleanly inside "View detailed score analysis"
    with st.expander("View detailed score analysis"):
        weights = policy.get("weights", {})
        r1, r2 = st.columns([1.0, 1.3], gap="medium")
        with r1:
            render_progress_bars([COMPONENT_LABELS[k] for k in comp_keys],comp_vals,
                                 [f"{v:.0f}/100" for v in comp_vals],fixed_max=100,slim=True,hints=comp_hints)
        with r2:
            render_section_header("Score weights & contributions")
            comp_rows = [
                {
                    "Area": COMPONENT_LABELS[k],
                    "Score (0–100)": round(float(row.get(f"comp_{k}", 0)), 1),
                    "Typical (Median)": round(float(cohort_medians.get(k, 0)), 1) if k in cohort_medians else None,
                    "Weight": f"{float(weights.get(k, 0))*100:.0f}%",
                    "Score Contribution": round(float(row.get(f"pts_{k}", 0)), 2),
                }
                for k in ("growth", "cost", "quality", "balance", "logistics")
            ]
            comp_rows.append(
                {
                    "Area": "Total Growth Score",
                    "Score (0–100)": None,
                    "Typical (Median)": round(float(run.reference.get("gpi_median", 0)), 1),
                    "Weight": "100%",
                    "Score Contribution": round(float(row.get("gpi", 0)), 2),
                }
            )
            st.dataframe(pd.DataFrame(comp_rows), width="stretch", hide_index=True)
            st.caption(row.get("score_explanation", ""))
        st.plotly_chart(chart_channel_breakdown(row, currency=currency), width="stretch", theme=None)

    # Peer Comparison & Scenario Planner tabs
    tab_peer, tab_sim = st.tabs(["Similar restaurants", "What if?"])

    with tab_peer:
        with st.container(border=True, key="dqpanel_scorecard6"):
            bench_df = compute_peer_benchmarks(run.restaurants, selected_id)
            if not bench_df.empty:
                has_cluster = "Cluster_median" in bench_df.columns
                sim_n = int(bench_df["Cluster_n"].iloc[0]) if has_cluster else int(bench_df["Portfolio_n"].iloc[0])
                all_n = int(bench_df["Portfolio_n"].iloc[0])
                sim_lbl = f"Similar restaurants ({grp_label}, n={sim_n:,})" if has_cluster else f"All restaurants (n={all_n:,})"
                render_section_header(
                    "How this restaurant compares",
                    f"Compared against {sim_lbl} and all {all_n:,} eligible restaurants in the portfolio.",
                )

                peer_specs = [
                    ("total_revenue", "Monthly Revenue", "money", None),
                    ("margin", "Profit Margin", "pp", None),
                    ("gpi", "Growth Score (out of 100)", "pts", 100.0),
                    ("orders", "Monthly Orders", "int", None),
                    ("cost_burden", "Food & Operating Costs (% of sales)", "pp", 100.0),
                ]
                pair_items = []
                for mkey, mlbl, kind, fmax in peer_specs:
                    match = bench_df[bench_df["metric_key"] == mkey]
                    if match.empty:
                        continue
                    mr = match.iloc[0]
                    bv = float(mr["branch_value"])
                    pv = float(mr["Cluster_median"]) if has_cluster else float(mr["Portfolio_median"])
                    av = float(mr["Portfolio_median"])

                    def _fv(v: float, k: str) -> str:
                        if k == "money":
                            return format_currency(v, currency, True)
                        if k == "pp":
                            return f"{v*100:.1f}%"
                        if k == "pts":
                            return f"{v:.0f}/100"
                        return f"{v:,.0f}"

                    va_bar = bv * 100.0 if kind == "pp" else bv
                    vb_bar = pv * 100.0 if kind == "pp" else pv
                    note = explain_peer_comparison(mlbl.split(" (")[0], bv, pv, kind, peer_desc="similar restaurants", currency=currency)
                    note += f" (All restaurants median: {_fv(av, kind)}.)"
                    pair_items.append(
                        {
                            "name": mlbl,
                            "val_a": va_bar,
                            "val_b": vb_bar,
                            "fmt_a": _fv(bv, kind),
                            "fmt_b": _fv(pv, kind),
                            "fixed_max": fmax,
                            "note": note,
                        }
                    )
                render_paired_bars(pair_items, label_a="This restaurant", label_b="Similar restaurants")

    with tab_sim:
        st.caption("Estimates only — test simple 'what if' changes without changing any saved data.")

        def _reset_sim(rid: str) -> None:
            for k in (
                f"sim_cogs_{rid}",
                f"sim_opex_{rid}",
                f"sim_comm_{rid}",
                f"sim_aov_pct_{rid}",
                f"sim_ord_pct_{rid}",
                f"sim_sd_pct_{rid}",
                f"sim_shift_sd_{rid}",
                f"sim_shift_in_{rid}",
            ):
                st.session_state[k] = 0.0

        with st.container(border=True, key="dqpanel_scorecard7"):
            s1, s2, s3 = st.columns(3)
            with s1:
                d_cogs = st.slider(
                    f"Food costs change (now {float(row['COGSRate'])*100:.1f}%)",
                    -10.0, 10.0, 0.0, 0.5, format="%+.1f pp", key=f"sim_cogs_{selected_id}",
                )
                d_opex = st.slider(
                    f"Operating expenses change (now {float(row['OPEXRate'])*100:.1f}%)",
                    -10.0, 10.0, 0.0, 0.5, format="%+.1f pp", key=f"sim_opex_{selected_id}",
                )
                d_comm = st.slider(
                    f"Delivery app commission (now {float(row['CommissionRate'])*100:.1f}%)",
                    -10.0, 10.0, 0.0, 0.5, format="%+.1f pp", key=f"sim_comm_{selected_id}",
                )
            with s2:
                aov_pct = st.slider(
                    f"Average order value change (now {format_currency(row['AOV'], currency, True)})",
                    -25.0, 35.0, 0.0, 1.0, format="%+.0f%%", key=f"sim_aov_pct_{selected_id}",
                )
                ord_pct = st.slider(
                    f"Monthly orders change (now {int(round(float(row['orders']))):,})",
                    -30.0, 40.0, 0.0, 1.0, format="%+.0f%%", key=f"sim_ord_pct_{selected_id}",
                )
                sd_pct = st.slider(
                    f"Self-delivery cost change (now {format_currency(row['DeliveryCostOrder'], currency, True)})",
                    -40.0, 50.0, 0.0, 2.0, format="%+.0f%%", key=f"sim_sd_pct_{selected_id}",
                )
            with s3:
                shift_sd = st.slider("Shift app orders → self-delivery", 0.0, 40.0, 0.0, 1.0, format="%.0f pp", key=f"sim_shift_sd_{selected_id}")
                shift_in = st.slider("Shift app orders → in-store", 0.0, 40.0, 0.0, 1.0, format="%.0f pp", key=f"sim_shift_in_{selected_id}")
                st.button("Reset changes", key=f"sim_reset_{selected_id}", on_click=_reset_sim, args=(selected_id,), width="stretch")

            sim = simulate_what_if(
                row,
                run.reference,
                policy,
                delta_opex_pp=d_opex,
                delta_cogs_pp=d_cogs,
                delta_comm_pp=d_comm,
                aov_mult=1.0 + aov_pct / 100.0,
                orders_mult=1.0 + ord_pct / 100.0,
                sd_cost_mult=1.0 + sd_pct / 100.0,
                shift_platform_to_sd_pp=shift_sd,
                shift_platform_to_instore_pp=shift_in,
            )

        with st.container(key="sim_kpi_row"):
            sc1, sc2, sc3, sc4 = st.columns(4, gap="medium")
            with sc1:
                dg = float(sim["gpi"]) - float(row["gpi"])
                render_kpi_card("Simulated Score", f"{sim['gpi']:.0f}/100", icon="bars_up", footnote=f"{'▲' if dg>0 else ('▼' if dg<0 else '—')} {dg:+.1f} pts vs current")
            with sc2:
                dp = float(sim["total_profit"]) - float(row["total_profit"])
                render_kpi_card("Simulated Profit", _fmt_compact(float(sim["total_profit"]), currency), icon="coins", footnote=f"{'▲' if dp>0 else ('▼' if dp<0 else '—')} {dp:+,.0f} delta", tone="neg" if sim["total_profit"] < 0 else "default")
            with sc3:
                dm = (float(sim["margin"]) - float(row["margin"])) * 100.0
                render_kpi_card("Simulated Margin", format_pct(sim["margin"], 1), icon="percent", footnote=f"{'▲' if dm>0 else ('▼' if dm<0 else '—')} {dm:+.1f} pp vs current", tone="neg" if sim["margin"] < 0 else "default")
            with sc4:
                render_kpi_card("Next Action", action_name(sim["action_code"]), icon="store", footnote=f"Was: {action_name(row['action_code'])}")

        render_meaning_box(explain_scenario_changes(row, sim, currency=currency))

        def _arrow(d: float, fmt: str) -> str:
            if abs(d) < 1e-6:
                return "— No change"
            return ("▲ " if d > 0 else "▼ ") + fmt

        sim_tbl = pd.DataFrame(
            [
                ("Revenue", format_currency(row["total_revenue"], currency, True), format_currency(sim["total_revenue"], currency, True), _arrow(sim["total_revenue"] - row["total_revenue"], format_currency(sim["total_revenue"] - row["total_revenue"], currency, True))),
                ("Net Profit", format_currency(row["total_profit"], currency, True), format_currency(sim["total_profit"], currency, True), _arrow(sim["total_profit"] - row["total_profit"], format_currency(sim["total_profit"] - row["total_profit"], currency, True))),
                ("Profit Margin", format_pct(row["margin"], 1), format_pct(sim["margin"], 1), _arrow((sim["margin"] - row["margin"]) * 100.0, f"{(sim['margin']-row['margin'])*100:+.1f} pp")),
                ("Food & Operating Costs", format_pct(row["cost_burden"], 1), format_pct(sim["cost_burden"], 1), _arrow((sim["cost_burden"] - row["cost_burden"]) * 100.0, f"{(sim['cost_burden']-row['cost_burden'])*100:+.1f} pp")),
                ("App Share of All Orders", format_pct(row["agg_all"], 0), format_pct(sim["agg_all"], 0), _arrow((sim["agg_all"] - row["agg_all"]) * 100.0, f"{(sim['agg_all']-row['agg_all'])*100:+.1f} pp")),
                ("Growth Score", f"{format_gpi(row['gpi'])}/100", f"{format_gpi(sim['gpi'])}/100", _arrow(sim["gpi"] - row["gpi"], f"{sim['gpi']-row['gpi']:+.1f} pts")),
                ("Recommended Action", action_name(row["action_code"]), action_name(sim["action_code"]), "Changed" if sim["action_code"] != row["action_code"] else "— Same"),
            ],
            columns=["Metric", "Current", "Simulated", "Change"],
        )
        st.dataframe(sim_tbl, width="stretch", hide_index=True)
        st.caption("Assumptions: Simulated changes apply proportionally to this restaurant’s single-month snapshot against frozen portfolio benchmarks. Results are directional estimates, not guaranteed outcomes.")
