"""Build reproducible EDA and Machine Learning Jupyter notebooks from verified run artifacts."""

from __future__ import annotations

from pathlib import Path

import nbformat as nbf


def _md(text: str):
    return nbf.v4.new_markdown_cell(text)


def _code(text: str):
    return nbf.v4.new_code_cell(text)


def create_eda_notebook(out_path: Path) -> None:
    nb = nbf.v4.new_notebook()
    nb.metadata["kernelspec"] = {
        "display_name": "Python 3 (dineiq)",
        "language": "python",
        "name": "python3",
    }
    nb.cells = [
        _md(
            "# DineIQ — 01. Exploratory Data Analysis (Reproducible)\n\n"
            "> **Note on Data Mode:** This notebook consumes the active verified run pointed to by "
            "`artifacts/current_run.json`. If the active run reports `mode = demo`, all figures reflect "
            "the isolated **synthetic test fixture** — *never* real SkyCity Auckland restaurant findings.\n\n"
            "All metrics are imported directly from `src/` outputs with zero duplicated formulas."
        ),
        _code(
            "import json\n"
            "from pathlib import Path\n"
            "import numpy as np\n"
            "import pandas as pd\n"
            "import matplotlib.pyplot as plt\n"
            "import seaborn as sns\n\n"
            "import sys\n"
            "ROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\n"
            "(ROOT / 'reports').mkdir(parents=True, exist_ok=True)\n"
            "sys.path.insert(0, str(ROOT))\n\n"
            "from src.data.loader import load_verified_run\n\n"
            "sns.set_theme(style='whitegrid', palette=['#15283B', '#00685F', '#D97706', '#2563EB'])\n"
            "plt.rcParams['figure.dpi'] = 110\n"
            "run = load_verified_run(ROOT / 'artifacts')\n"
            "assert run.ok, run.error_message\n"
            "df = run.restaurants.copy()\n"
            "MODE = run.manifest['mode'].upper()\n"
            "CURR = run.manifest['currency']\n"
            "print(f'Run ID: {run.run_id} | Mode: {MODE} | Accepted n={len(df)} | Excluded={run.manifest[\"counts\"][\"excluded\"]} | Currency={CURR}')"
        ),
        _md("## 1. Data Quality, Accounting & Missingness Summary"),
        _code(
            "val = run.audit['validation']\n"
            "print('Raw rows:', val['raw_row_count'])\n"
            "print('Accepted:', val['accepted_count'])\n"
            "print('Excluded:', val['excluded_count'])\n"
            "print('Exact duplicates collapsed:', val['duplicate_collapsed_count'])\n"
            "print('Accounting balanced:', val['accounting_balanced'])\n"
            "print('Exclusion reasons:', val['exclusion_reason_counts'])\n"
            "print('IQR outlier counts (reported, never deleted):', run.eda_summary['iqr_outlier_counts'])\n"
            "if not run.exclusions.empty:\n"
            "    display(run.exclusions[['_source_row', 'RestaurantID', 'RestaurantName', 'exclusion_reason', 'exclusion_detail']])"
        ),
        _md("## 2. Distributions: Revenue, Profit, Margin, Orders, Growth & Cost Burden"),
        _code(
            "fig, axes = plt.subplots(2, 3, figsize=(14, 8))\n"
            "plots = [\n"
            "    ('total_revenue', f'Total Revenue ({CURR})', '#15283B'),\n"
            "    ('total_profit', f'Total Net Profit ({CURR})', '#00685F'),\n"
            "    ('margin', 'Net Profit Margin (fraction)', '#00685F'),\n"
            "    ('orders', 'Monthly Orders', '#15283B'),\n"
            "    ('growth_rate', 'Growth Rate (GF - 1)', '#D97706'),\n"
            "    ('cost_burden', 'Cost Burden (COGS + OPEX)', '#B42318'),\n"
            "]\n"
            "for ax, (col, title, color) in zip(axes.flat, plots):\n"
            "    s = pd.to_numeric(df[col], errors='coerce').dropna()\n"
            "    sns.histplot(s, kde=True, ax=ax, color=color, bins=16)\n"
            "    ax.axvline(s.median(), color='#15283B', linestyle='--', linewidth=1.2, label=f'Median={s.median():.2f}')\n"
            "    ax.set_title(f'{title} (n={len(s)})', fontsize=10, fontweight='bold')\n"
            "    ax.legend(fontsize=8)\n"
            "fig.suptitle(f'DineIQ Portfolio Distributions [{MODE} · {run.run_id}]', fontsize=13, fontweight='bold', y=1.01)\n"
            "plt.tight_layout()\n"
            "plt.savefig(ROOT / 'reports' / 'fig_eda_distributions.png', bbox_inches='tight')\n"
            "plt.show()"
        ),
        _md("## 3. Regional, Cuisine & Segment Performance (Portfolio Margin vs Median)"),
        _code(
            "for grp_key, label in [('by_subregion', 'Subregion'), ('by_cuisine', 'CuisineType'), ('by_segment', 'Segment')]:\n"
            "    print(f'\\n--- {label} ---')\n"
            "    display(pd.DataFrame(run.eda_summary[grp_key]))"
        ),
        _code(
            "ch_df = pd.DataFrame(run.eda_summary['channel_totals']).T.reset_index().rename(columns={'index': 'Channel'})\n"
            "display(ch_df)\n"
            "fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))\n"
            "x = np.arange(len(ch_df))\n"
            "ax[0].bar(x - 0.18, ch_df['revenue'], width=0.36, label='Revenue', color='#15283B')\n"
            "ax[0].bar(x + 0.18, ch_df['profit'], width=0.36, label='Net Profit', color='#00685F')\n"
            "ax[0].set_xticks(x); ax[0].set_xticklabels(ch_df['Channel'])\n"
            "ax[0].set_ylabel(CURR); ax[0].set_title(f'Channel Revenue vs Net Profit [{MODE}]', fontweight='bold')\n"
            "ax[0].legend()\n"
            "sns.scatterplot(data=df, x='agg_all', y='margin', hue='action_code', s=22, alpha=0.65, ax=ax[1],\n"
            "                palette={'REVIEW_EXPANSION': '#00685F', 'OPTIMIZE': '#1D4ED8', 'REBALANCE': '#B54708', 'HOLD': '#B42318'})\n"
            "ax[1].axvline(0.60, color='#B54708', linestyle='--', linewidth=1, label='60% exposure threshold')\n"
            "ax[1].axhline(0.10, color='#15283B', linestyle=':', linewidth=1, label='10% margin floor')\n"
            "ax[1].set_xlabel('Platform Exposure (All Orders)'); ax[1].set_ylabel('Net Profit Margin')\n"
            "ax[1].set_title(f'Platform Exposure vs Margin [{MODE}]', fontweight='bold')\n"
            "ax[1].legend(fontsize=7.5)\n"
            "plt.tight_layout()\n"
            "plt.savefig(ROOT / 'reports' / 'fig_eda_channels_exposure.png', bbox_inches='tight')\n"
            "plt.show()"
        ),
        _md("## 4. Correlation Heatmap Across Key Operational & Financial Features"),
        _code(
            "corr_df = pd.DataFrame(run.eda_summary['correlations'])\n"
            "fig, ax = plt.subplots(figsize=(10.5, 8))\n"
            "mask = np.triu(np.ones_like(corr_df, dtype=bool))\n"
            "sns.heatmap(corr_df, mask=mask, annot=True, fmt='.2f', cmap='RdBu_r', center=0, vmin=-1, vmax=1, ax=ax, annot_kws={'size': 8})\n"
            "ax.set_title(f'Pearson Correlation Matrix (n={len(df)}) [{MODE}]', fontsize=12, fontweight='bold')\n"
            "plt.tight_layout()\n"
            "plt.savefig(ROOT / 'reports' / 'fig_eda_correlations.png', bbox_inches='tight')\n"
            "plt.show()"
        ),
        _md(
            "## 5. Interpretation Note\n\n"
            "Associations in a single snapshot **do not establish causation**. Portfolio margin (revenue-weighted `ΣP / ΣR`) "
            "differs from branch median margin whenever branch sizes vary. Re-run this notebook after replacing the input "
            "with the real SkyCity Auckland dataset to generate production research findings."
        ),
    ]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fh:
        nbf.write(nb, fh)


def create_ml_notebook(out_path: Path) -> None:
    nb = nbf.v4.new_notebook()
    nb.metadata["kernelspec"] = {
        "display_name": "Python 3 (dineiq)",
        "language": "python",
        "name": "python3",
    }
    nb.cells = [
        _md(
            "# DineIQ — 02. Machine Learning, PCA, Clustering & GPI Sensitivity\n\n"
            "> **Note on Data Mode:** Reads the verified batch run at `artifacts/current_run.json`. "
            "When `mode = demo`, metrics document pipeline behavior on synthetic data — *not* real research results."
        ),
        _code(
            "import json, sys\n"
            "from pathlib import Path\n"
            "import numpy as np\n"
            "import pandas as pd\n"
            "import matplotlib.pyplot as plt\n"
            "import seaborn as sns\n"
            "from scipy.cluster.hierarchy import dendrogram\n\n"
            "ROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\n"
            "(ROOT / 'reports').mkdir(parents=True, exist_ok=True)\n"
            "sys.path.insert(0, str(ROOT))\n"
            "from src.data.loader import load_verified_run\n\n"
            "sns.set_theme(style='whitegrid')\n"
            "run = load_verified_run(ROOT / 'artifacts')\n"
            "assert run.ok, run.error_message\n"
            "MODE = run.manifest['mode'].upper()\n"
            "sel = run.model_metadata['selected_model']\n"
            "print(f'Run: {run.run_id} | Mode: {MODE} | Selected: {sel[\"algorithm\"]} k={sel[\"k\"]} | PCs={sel[\"n_pcs_retained\"]} ({sel[\"variance_retained\"]*100:.1f}% var)')\n"
            "print('Rationale:', sel['selection_rationale'])"
        ),
        _md("## 1. PCA Explained Variance & Top Loadings"),
        _code(
            "pv = run.pca_variance\n"
            "fig, ax = plt.subplots(1, 2, figsize=(13, 4.4))\n"
            "colors = ['#00685F' if r else '#CBD5E1' for r in pv['retained']]\n"
            "ax[0].bar(pv['component'], pv['explained_variance_ratio'] * 100, color=colors)\n"
            "ax[0].plot(pv['component'], pv['cumulative_variance_ratio'] * 100, color='#15283B', marker='o', linewidth=2)\n"
            "ax[0].axhline(90, color='#B54708', linestyle='--', linewidth=1)\n"
            "ax[0].set_ylabel('Variance Explained (%)'); ax[0].set_title(f'PCA Scree & Cumulative [{MODE}]', fontweight='bold')\n"
            "ax[0].tick_params(axis='x', rotation=45)\n\n"
            "top_l = run.loadings[run.loadings['component'] == 'PC1'].head(10).iloc[::-1]\n"
            "ax[1].barh(top_l['feature'], top_l['loading'], color=['#00685F' if v >= 0 else '#B42318' for v in top_l['loading']])\n"
            "ax[1].axvline(0, color='#15283B', linewidth=0.9)\n"
            "ax[1].set_title(f'PC1 Top 10 Feature Loadings [{MODE}]', fontweight='bold')\n"
            "plt.tight_layout()\n"
            "plt.savefig(ROOT / 'reports' / 'fig_ml_pca.png', bbox_inches='tight')\n"
            "plt.show()"
        ),
        _md("## 2. Candidate Clustering Model Evaluation (K-Means vs Ward Hierarchical)"),
        _code(
            "cand = run.candidates\n"
            "display(cand.drop(columns=['cluster_sizes_json'], errors='ignore'))\n"
            "fig, ax = plt.subplots(1, 2, figsize=(12.5, 4.2))\n"
            "for algo, col, mk in [('kmeans', '#00685F', 'o'), ('ward', '#15283B', 'D')]:\n"
            "    sub = cand[cand['algorithm'] == algo].sort_values('k')\n"
            "    ax[0].plot(sub['k'], sub['silhouette'], marker=mk, color=col, linewidth=2, label=algo.upper())\n"
            "ax[0].set_xlabel('k'); ax[0].set_ylabel('Silhouette Score')\n"
            "ax[0].set_title(f'Silhouette Comparison [{MODE}]', fontweight='bold'); ax[0].legend()\n"
            "km = cand[cand['algorithm'] == 'kmeans'].sort_values('k')\n"
            "ax[1].plot(km['k'], km['inertia'], marker='o', color='#15283B', linewidth=2)\n"
            "ax[1].set_xlabel('k'); ax[1].set_ylabel('Inertia (SSE)')\n"
            "ax[1].set_title(f'K-Means Elbow Curve [{MODE}]', fontweight='bold')\n"
            "plt.tight_layout()\n"
            "plt.savefig(ROOT / 'reports' / 'fig_ml_model_eval.png', bbox_inches='tight')\n"
            "plt.show()"
        ),
        _md("## 3. Ward Hierarchical Dendrogram"),
        _code(
            "if run.dendrogram.get('available'):\n"
            "    z = np.asarray(run.dendrogram['linkage'], dtype=float)\n"
            "    trunc = bool(run.dendrogram.get('truncated', False))\n"
            "    plt.figure(figsize=(13, 4.8))\n"
            "    if trunc:\n"
            "        dendrogram(z, truncate_mode='lastp', p=30, leaf_rotation=90, leaf_font_size=8,\n"
            "                   color_threshold=0, above_threshold_color='#00685F')\n"
            "        plt.title(f'Ward Hierarchical Dendrogram — Top 30 Merges [{MODE} · {run.run_id}]', fontweight='bold')\n"
            "    else:\n"
            "        dendrogram(z, labels=run.dendrogram.get('leaf_labels'), leaf_rotation=90, leaf_font_size=7,\n"
            "                   color_threshold=0, above_threshold_color='#00685F')\n"
            "        plt.title(f'Ward Hierarchical Dendrogram [{MODE} · {run.run_id}]', fontweight='bold')\n"
            "    plt.ylabel('Euclidean Distance (Retained PCs)')\n"
            "    plt.tight_layout()\n"
            "    plt.savefig(ROOT / 'reports' / 'fig_ml_dendrogram.png', bbox_inches='tight')\n"
            "    plt.show()\n"
            "else:\n"
            "    print('Dendrogram unavailable:', run.dendrogram.get('reason'))"
        ),
        _md("## 4. Cluster Profiles, PCA Projection & Robustness Checks"),
        _code(
            "df = run.restaurants\n"
            "plt.figure(figsize=(9, 5.5))\n"
            "sns.scatterplot(data=df, x='pc1', y='pc2', hue='cluster_label', style='cluster_label', s=28, alpha=0.72,\n"
            "                palette=['#00685F', '#15283B', '#D97706', '#2563EB', '#9333EA'][:df['cluster_label'].nunique()])\n"
            "plt.xlabel(f\"PC1 ({sel['pc1_variance']*100:.1f}% variance)\")\n"
            "plt.ylabel(f\"PC2 ({sel['pc2_variance']*100:.1f}% variance)\")\n"
            "plt.title(f'Discovered Clusters in PCA Space [{MODE} · {sel[\"algorithm\"].upper()} k={sel[\"k\"]}]', fontweight='bold')\n"
            "plt.legend(bbox_to_anchor=(1.02, 1), loc='upper left', fontsize=8)\n"
            "plt.tight_layout()\n"
            "plt.savefig(ROOT / 'reports' / 'fig_ml_clusters_pca.png', bbox_inches='tight')\n"
            "plt.show()\n\n"
            "display(run.profiles[['cluster_id', 'cluster_label', 'branch_count', 'orders_median', 'margin_median', 'growth_rate_median', 'cost_burden_median', 'agg_all_median', 'gpi_median']])\n"
            "print('\\n5-Variant Redundancy & Geography Comparison:')\n"
            "display(pd.DataFrame(sel.get('clustering_variants', [])))\n"
            "print('\\nNumeric-only category dominance check:', run.model_metadata['numeric_only_comparison'])\n"
            "print('DBSCAN check:', {k: v for k, v in run.dbscan.items() if k != 'trials'})\n"
            "if run.policy_review.get('available'):\n"
            "    print('\\nRegional HOLD Policy Diagnostic:')\n"
            "    display(pd.DataFrame(run.policy_review['by_subregion']))"
        ),
        _md("## 5. GPI Weight Sensitivity Analysis (±5pp & No-Logistics Variant)"),
        _code(
            "display(run.sensitivity)\n"
            "sens = run.sensitivity.sort_values('action_changes')\n"
            "plt.figure(figsize=(10, 4.5))\n"
            "plt.barh(sens['scenario'], sens['action_changes'], color='#15283B')\n"
            "plt.xlabel('Branches Changing Priority Action (count)')\n"
            "plt.title(f'GPI Weight Sensitivity Analysis [{MODE}]', fontweight='bold')\n"
            "plt.tight_layout()\n"
            "plt.savefig(ROOT / 'reports' / 'fig_ml_sensitivity.png', bbox_inches='tight')\n"
            "plt.show()"
        ),
    ]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fh:
        nbf.write(nb, fh)


if __name__ == "__main__":
    create_eda_notebook(Path("notebooks/01_EDA.ipynb"))
    create_ml_notebook(Path("notebooks/02_Machine_Learning.ipynb"))
    print("Generated notebooks/01_EDA.ipynb and notebooks/02_Machine_Learning.ipynb")
