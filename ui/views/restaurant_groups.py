"""Page 2 — Business-friendly Restaurant Groups with range-and-dot comparison and 4 clear tabs."""

from __future__ import annotations

from html import escape

import pandas as pd
import streamlit as st

from src.analytics.filters import restaurant_options
from src.analytics.insights import (
    compute_group_comparison_stats,
    explain_group_difference,
    explain_group_headline,
    explain_group_loss_banner,
    group_card_summary,
    group_display_name,
    visible_profiles,
)
from src.data.loader import LoadedRun
from src.utils.formatting import format_compact_with_currency as _fmt_rev
from ui.charts import chart_theme, cluster_charts
from ui.charts.cluster_charts import chart_pca_clusters
from ui.charts.model_charts import (
    chart_cluster_profile_heatmap,
    chart_dendrogram,
    chart_elbow_inertia,
    chart_model_candidates,
    chart_pca_loadings,
    chart_pca_variance,
    chart_sensitivity,
)
from ui.components.cards import render_meaning_box, render_section_header
from ui.components.cuisine_images import get_image_data_uri
from ui.components.layouts import render_empty_filter_state, render_page_title
from ui.theme.labels import action_name


def _open_details(branch_id: str) -> None:
    st.session_state["detail_origin"] = "Clusters"
    st.session_state["selected_branch_id"] = str(branch_id)
    st.session_state["active_page"] = "Scorecard"


def render(run: LoadedRun, filtered_df: pd.DataFrame) -> None:
    """Render the Restaurant groups page using precomputed model memberships."""
    manifest = run.manifest
    currency = str(manifest.get("currency", "NZD"))
    meta = run.model_metadata
    sel_model = meta.get("selected_model", {})
    clustering_ok = bool(meta.get("clustering_available", False))

    render_page_title(
        title="Restaurant groups",
        subtitle="Compare restaurants with similar costs, order volumes and delivery patterns.",
    )

    if filtered_df.empty:
        render_empty_filter_state("cl_empty_reset")
        return

    if not clustering_ok:
        st.warning("Group profiles are unavailable for this run. Dashboard and Restaurant details remain active.")
        return

    profiles = visible_profiles(filtered_df)
    group_stats = compute_group_comparison_stats(filtered_df)
    st.caption(f"{len(filtered_df):,} restaurants in this selection · Group membership stays fixed when filters change.")
    total_all = len(filtered_df)

    # Business-friendly group summary cards
    if not profiles.empty:
        g_cols = st.columns(len(profiles), gap="medium")
        accents = ["#FF513F", "#19191D", "#4B5563", "#16804B"]
        for idx, (col, (_, r)) in enumerate(zip(g_cols, profiles.iterrows())):
            cid = int(r["cluster_id"])
            accent = accents[idx % len(accents)]
            disp_name = group_display_name(str(r["cluster_label"]))
            grp_visible = filtered_df[filtered_df["cluster_id"] == cid]
            sample_rows = grp_visible.head(4)
            avatars_html = "".join(
                f'<img src="{get_image_data_uri(sr["RestaurantID"], sr["CuisineType"])}" alt="{escape(str(sr["CuisineType"]))}" />'
                for _, sr in sample_rows.iterrows()
            )
            med_m = float(r["margin_median"])
            m_color = "#C93636" if med_m < 0 else "#16804B"
            share_pct = (int(r["branch_count"]) / total_all) * 100.0
            summary_txt = group_card_summary(r.to_dict())

            with col:
                with st.container(border=True, key=f"dqpanel_clusters0_{cid}"):
                    st.markdown(
                        f'<div style="border-left:4px solid {accent};padding-left:0.9rem;margin-bottom:0.75rem;min-height:178px;">'
                        '<div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;flex-wrap:wrap;">'
                        f'<span style="font-size:17px;font-weight:700;color:#151518;">{escape(disp_name)}</span>'
                        f'<div class="dq-avatar-stack">{avatars_html}</div></div>'
                        f'<div style="font-size:clamp(23px,1.9vw,30px);font-weight:750;color:#151518;margin:0.3rem 0 0.2rem 0;letter-spacing:-0.025em;">'
                        f'{len(grp_visible):,} restaurants <span style="font-size:14px;font-weight:600;color:#62646C;">({share_pct:.0f}% of selection)</span></div>'
                        f'<div aria-hidden="true" style="background:#edeef1;border-radius:6px;height:7px;overflow:hidden;margin:10px 0 14px">'
                        f'<div style="width:{share_pct:.3f}%;height:100%;background:{accent};border-radius:6px"></div></div>'
                        f'<div style="font-size:13.5px;color:#55565C;margin-bottom:0.45rem;">'
                        f'Median profit margin: <strong style="color:{m_color};">{med_m * 100:.1f}%</strong> · '
                        f'Median Growth Score: <strong style="color:#151518;">{float(r["gpi_median"]):.1f}/100</strong></div>'
                        f'<div style="font-size:14px;color:#393941;line-height:1.6;">'
                        f'<strong>Typical results:</strong> {escape(summary_txt["strength"])}<br>'
                        f'<strong>Check:</strong> {escape(summary_txt["challenge"])}<br>'
                        f'<strong>Suggested focus:</strong> {escape(summary_txt["focus"])}</div>'
                        '</div>',
                        unsafe_allow_html=True,
                    )
                    if st.button(
                        f"View {disp_name.lower()}",
                        key=f"grp_view_btn_{cid}",
                        width="stretch",
                    ):
                        st.session_state["grp_preview_cid"] = cid

    # Optional inline restaurant list when user clicks "View ..." on a group card
    preview_cid = st.session_state.get("grp_preview_cid")
    if preview_cid is not None and not profiles.empty:
        sub_match = profiles[profiles["cluster_id"] == preview_cid]
        if not sub_match.empty:
            p_name = group_display_name(str(sub_match.iloc[0]["cluster_label"]))
            g_list = filtered_df[filtered_df["cluster_id"] == preview_cid].sort_values("gpi", ascending=False)
            with st.container(border=True, key="dqpanel_clusters1"):
                h1, h2 = st.columns([4, 1], vertical_alignment="center")
                with h1:
                    render_section_header(
                        f"{p_name} ({len(g_list):,} visible)",
                        "Sorted by growth score. Choose a row to open its details.",
                    )
                with h2:
                    if st.button("Hide list", key="grp_hide_list", width="stretch"):
                        st.session_state["grp_preview_cid"] = None
                        st.rerun()
                if not g_list.empty:
                    disp_df = pd.DataFrame(
                        {
                            "ID": g_list["RestaurantID"].astype(str),
                            "Restaurant": g_list["RestaurantName"].astype(str),
                            "Region": g_list["Subregion"].astype(str),
                            "Cuisine": g_list["CuisineType"].astype(str),
                            "Profit Margin": g_list["margin"].map(lambda v: f"{float(v) * 100:.1f}%"),
                            "Growth Score": g_list["gpi"].map(lambda v: f"{float(v):.1f}/100"),
                            "Recommended Action": g_list["action_code"].map(action_name),
                        }
                    )
                    event = st.dataframe(
                        disp_df,
                        width="stretch",
                        hide_index=True,
                        on_select="rerun",
                        selection_mode="single-row",
                        key=f"group_list_{preview_cid}_{hash(tuple(disp_df.ID))}",
                    )
                    if event.selection.rows:
                        _open_details(disp_df.iloc[event.selection.rows[0]]["ID"])
                        st.rerun()

    # Primary 4-tab visual analytics panel (no overcrowded scatter circles!)
    with st.container(border=True, key="dqpanel_group_map"):
        tab_cmp, tab_cui, tab_str, tab_dist = st.tabs(
            ["Group comparison", "Cuisines", "Strengths", "Distribution"]
        )

        with tab_cmp:
            headline = explain_group_headline(group_stats)
            render_section_header("How the groups compare", headline)
            st.markdown(cluster_charts.range_dot_comparison_html(group_stats), unsafe_allow_html=True)
            loss_banner = explain_group_loss_banner(group_stats)
            st.markdown(f'<div class="dq-rg-banner">{escape(loss_banner)}</div>', unsafe_allow_html=True)

        with tab_cui:
            st.caption("Each rectangle represents a cuisine. Larger areas mean more restaurants.")
            chart_theme.show(cluster_charts.cuisines(filtered_df))
            with st.expander("Detailed cuisine breakdown"):
                cui_tbl = (
                    filtered_df.assign(CuisineType=filtered_df["CuisineType"].fillna("Unknown"))
                    .groupby("CuisineType", sort=True)
                    .agg(
                        Restaurants=("RestaurantID", "size"),
                        Revenue=("total_revenue", "sum"),
                        Median_Margin=("margin", "median"),
                        Median_Score=("gpi", "median"),
                    )
                    .reset_index()
                    .sort_values("Restaurants", ascending=False)
                )
                cui_tbl["Share"] = (cui_tbl["Restaurants"] / max(1, len(filtered_df)) * 100.0).map(lambda v: f"{v:.1f}%")
                cui_tbl["Revenue"] = cui_tbl["Revenue"].map(lambda v: _fmt_rev(float(v), currency))
                cui_tbl["Median margin"] = cui_tbl["Median_Margin"].map(lambda v: f"{float(v) * 100:.1f}%")
                cui_tbl["Median score"] = cui_tbl["Median_Score"].map(lambda v: f"{float(v):.1f}/100")
                st.dataframe(
                    cui_tbl[["CuisineType", "Restaurants", "Share", "Revenue", "Median margin", "Median score"]].rename(
                        columns={"CuisineType": "Cuisine"}
                    ),
                    width="stretch",
                    hide_index=True,
                )

        with tab_str:
            st.caption("Median scores out of 100. Green indicates stronger performance, including better cost control.")
            chart_theme.show(cluster_charts.strengths(filtered_df))

        with tab_dist:
            st.caption(
                "Darker squares show where the most restaurants cluster by profit margin and growth score — "
                "avoiding overlapping dots. Hover any cell for its exact restaurant count."
            )
            chart_theme.show(cluster_charts.density_heatmap(filtered_df))

    if len(profiles) >= 2:
        p0, p1 = profiles.sort_values("cluster_id").iloc[0], profiles.sort_values("cluster_id").iloc[1]
        n0 = group_display_name(str(p0["cluster_label"]))
        n1 = group_display_name(str(p1["cluster_label"]))

        c_bar, c_tbl = st.tabs(["Charts", "Table"])
        with c_tbl:
            with st.container(border=True, key="dqpanel_clusters2"):
                render_section_header("Side-by-side comparison", "Medians show the middle value in each selected group.")
                cmp_rows = [
                    ("Number of restaurants (total)", f"{int(p0['branch_count']):,} ({float(p0['branch_share']) * 100:.0f}%)", f"{int(p1['branch_count']):,} ({float(p1['branch_share']) * 100:.0f}%)"),
                    (f"Combined revenue (total, {currency})", _fmt_rev(float(p0["cluster_total_revenue"]), currency), _fmt_rev(float(p1["cluster_total_revenue"]), currency)),
                    ("Profit margin (median)", f"{float(p0['margin_median']) * 100:.1f}%", f"{float(p1['margin_median']) * 100:.1f}%"),
                    ("Monthly orders (median)", f"{float(p0['orders_median']):,.0f}", f"{float(p1['orders_median']):,.0f}"),
                    ("Food & operating costs (median)", f"{float(p0['cost_burden_median']) * 100:.1f}%", f"{float(p1['cost_burden_median']) * 100:.1f}%"),
                    ("App share of all orders", f"{float(p0['agg_all_median']) * 100:.0f}% of orders", f"{float(p1['agg_all_median']) * 100:.0f}% of orders"),
                    ("Growth Score (median)", f"{float(p0['gpi_median']):.1f}/100", f"{float(p1['gpi_median']):.1f}/100"),
                ]
                st.dataframe(pd.DataFrame(cmp_rows, columns=["Metric", n0, n1]), width="stretch", hide_index=True)

        with c_bar:
            with st.container(border=True, key="dqpanel_clusters3"):
                render_section_header("Cost and app reliance", "Median percentage rates for each restaurant group.")
                chart_theme.show(
                    chart_theme.columns(
                        [(n, [100 * float(r[k]) for k in ("margin_median", "cost_burden_median", "agg_all_median")]) for n, r in [(n0, p0), (n1, p1)]],
                        ["Profit margin", "Cost share", "App orders"],
                    ).update_yaxes(ticksuffix="%")
                )

    with st.container(border=True, key="dqpanel_clusters4"):
        render_section_header("What makes these groups different?" if len(profiles) > 1 else "Your selection")
        diffs = explain_group_difference(profiles)
        st.markdown("\n".join(f"- {d}" for d in diffs))
        render_meaning_box(
            "Use groups to spot broad patterns quickly, then always open an individual restaurant’s details before making any business decision."
        )

    # Technical & academic evaluation charts preserved neatly inside Model details
    with st.expander("Model details"):
        t_eval, t_map, t_bubble, t_pca, t_heat, t_rob, t_sens, t_audit = st.tabs(
            [
                "Model comparison",
                "PCA cluster map",
                "Bubble scatter",
                "PCA & loadings",
                "Group median heatmap",
                "Feature relationships & DBSCAN",
                "Effect of changing score weights",
                "Data audit",
            ]
        )
        with t_eval:
            st.markdown(f"**Selection rationale:** {sel_model.get('selection_rationale', '')}")
            for flag in sel_model.get("quality_flags", []):
                st.caption(f"• {flag}")
            c1, c2 = st.columns(2)
            with c1:
                st.plotly_chart(chart_model_candidates(run.candidates), width="stretch", theme=None)
            with c2:
                st.plotly_chart(chart_elbow_inertia(run.candidates), width="stretch", theme=None)
            if not run.candidates.empty:
                st.dataframe(run.candidates.drop(columns=["cluster_sizes_json"], errors="ignore").round(4), width="stretch", hide_index=True)
            st.plotly_chart(chart_dendrogram(run.dendrogram), width="stretch", theme=None)

        with t_map:
            st.markdown(
                "Each point represents a restaurant projected onto the first two principal components. "
                "Closer points share more similar operating characteristics."
            )
            id_opts = filtered_df["RestaurantID"].astype(str).tolist()
            default_idx = id_opts.index(st.session_state["selected_branch_id"]) if st.session_state.get("selected_branch_id") in id_opts else 0
            options = restaurant_options(filtered_df)
            p_sel, p_btn = st.columns([3.4, 1.0], vertical_alignment="bottom")
            with p_sel:
                highlight_id = st.selectbox(
                    "Choose a restaurant to highlight",
                    options=id_opts,
                    index=default_idx,
                    format_func=options.get,
                    key="cluster_branch_picker",
                )
            with p_btn:
                st.button(
                    "View details →",
                    type="primary",
                    width="stretch",
                    key="cluster_open_scorecard",
                    on_click=_open_details,
                    args=(highlight_id,),
                )
            st.plotly_chart(
                chart_pca_clusters(
                    filtered_df,
                    pc1_var=float(sel_model.get("pc1_variance", 0.0)),
                    pc2_var=float(sel_model.get("pc2_variance", 0.0)),
                    selected_id=highlight_id,
                    currency=currency,
                ),
                width="stretch",
                theme=None,
            )

        with t_bubble:
            st.caption("Preserved for academic evaluation. Each bubble is one restaurant; larger bubbles mean more monthly orders.")
            chart_theme.show(cluster_charts.bubbles(filtered_df))

        with t_pca:
            c1, c2 = st.columns(2)
            with c1:
                st.plotly_chart(chart_pca_variance(run.pca_variance), width="stretch", theme=None)
            with c2:
                pc_opts = sorted(run.loadings["component"].unique().tolist()) if not run.loadings.empty else ["PC1"]
                pc = st.selectbox("Component", options=pc_opts, key="pca_load_select")
                if not run.loadings.empty:
                    st.plotly_chart(chart_pca_loadings(run.loadings, component=pc, top_n=10), width="stretch", theme=None)

        with t_heat:
            st.plotly_chart(chart_cluster_profile_heatmap(run.profiles), width="stretch", theme=None)

        with t_rob:
            variants = sel_model.get("clustering_variants", [])
            if variants:
                st.markdown("**Feature-redundancy & geographic sensitivity variants**")
                st.dataframe(pd.DataFrame(variants), width="stretch", hide_index=True)
            det = run.audit.get("deterministic_audit", {})
            if det:
                st.markdown("**Deterministic relationships in source CSV**")
                st.caption(
                    f"GrowthFactor determined by Subregion: `{det.get('growth_factor_determined_by_subregion')}` · "
                    f"DeliveryCostPerOrder vs DeliveryRadiusKM corr: `{det.get('delivery_cost_radius_corr')}` · "
                    f"Delivery shares fixed within CuisineType: `{det.get('delivery_shares_fixed_within_cuisine')}`"
                )
            if run.dbscan.get("available"):
                st.markdown(f"**DBSCAN check:** eps=`{run.dbscan['selected_eps']}`, clusters=`{run.dbscan['clusters_found']}`, noise=`{run.dbscan['noise_count']}`")
                st.dataframe(pd.DataFrame(run.dbscan.get("trials", [])), width="stretch", hide_index=True)

        with t_sens:
            if not run.sensitivity.empty:
                st.plotly_chart(chart_sensitivity(run.sensitivity), width="stretch", theme=None)
                st.dataframe(run.sensitivity, width="stretch", hide_index=True)
            if run.policy_review.get("available"):
                pr = run.policy_review
                st.markdown("**Regional growth factor & HOLD rule review**")
                st.caption(
                    f"Approved: `{pr['approved_rule_summary']}` · Alternative: `{pr['alternative_rule_summary']}` · "
                    f"Branches changing action: **{pr['branches_changing_action']}** ({pr['branches_changing_pct']}%)"
                )
                st.dataframe(pd.DataFrame(pr.get("by_subregion", [])), width="stretch", hide_index=True)

        with t_audit:
            vs = run.audit.get("validation", {})
            st.caption(
                f"Raw: {vs.get('raw_row_count', 0):,} · Accepted: {vs.get('accepted_count', 0):,} · "
                f"Excluded: {vs.get('excluded_count', 0)} · Collapsed duplicates: {vs.get('duplicate_collapsed_count', 0)}"
            )
            for w in run.audit.get("warnings", []):
                st.caption(f"• {w}")
            if not run.exclusions.empty:
                st.dataframe(run.exclusions, width="stretch", hide_index=True)
