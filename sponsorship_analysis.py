"""
FIFA World Cup Sponsorship Analytics — Core Analysis Module
=============================================================
Loads the 6 verified CSV exports (Snowflake schema FWC26_SPONSORSHIP,
rebuilt to remove all fabricated/estimated figures) and produces:

  1. The defensible 6-cycle FIFA marketing revenue trend (2003-2026)
  2. The confirmed 2026 sponsor tier composition
  3. Cross-tier category overlap findings (real, not synthetic)

Every number here traces back to a `source_note` in the underlying
data. No venue-level dollar splits, no headcount-as-growth-proxy.

Usage:
    python sponsorship_analysis.py
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

# --------------------------------------------------------------
# Config
# --------------------------------------------------------------
DATA_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = DATA_DIR / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)

REQUIRED_FILES = [
    "dim_partnership_tiers",
    "dim_tournament_cycle",
    "dim_venues",
    "dim_organizations",
    "fact_fifa_marketing_revenue",
    "fact_sponsor_tier_assignments",
]


# --------------------------------------------------------------
# 1. Loading
# --------------------------------------------------------------
def load_csv(name: str) -> pd.DataFrame:
    """Load one exported table and normalize its column names.

    Snowflake exports column headers in uppercase by default, so we
    lowercase everything on load. This keeps every downstream reference
    to a column name predictable and consistent with the SQL schema.
    """
    path = DATA_DIR / f"{name}.csv"
    if not path.exists():
        raise FileNotFoundError(
            f"Expected {path.name} in {DATA_DIR}. "
            f"Re-export it from Snowflake if it's missing."
        )
    df = pd.read_csv(path)
    df.columns = [c.lower() for c in df.columns]
    return df


def load_all_tables() -> dict[str, pd.DataFrame]:
    """Load all 6 required tables into a single dict, keyed by table name."""
    tables = {name: load_csv(name) for name in REQUIRED_FILES}
    counts = ", ".join(f"{k}={len(v)}" for k, v in tables.items())
    print(f"Loaded 6 tables — {counts}")
    return tables


# --------------------------------------------------------------
# 2. Revenue trend analysis (the headline, defensible metric)
# --------------------------------------------------------------
def build_revenue_trend(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Join marketing revenue facts to cycle dimensions and sort chronologically."""
    revenue = tables["fact_fifa_marketing_revenue"]
    cycles = tables["dim_tournament_cycle"]

    trend = revenue.merge(cycles, on="cycle_id", how="left")
    trend = trend.sort_values("cycle_start_year").reset_index(drop=True)

    # Compute cycle-over-cycle growth for narrative use
    trend["revenue_growth_pct"] = (
        trend["marketing_revenue_usd_millions"].pct_change() * 100
    ).round(1)

    return trend


def plot_revenue_trend(trend: pd.DataFrame, save_path: Path) -> None:
    """Produce a clean, presentation-ready bar chart of the revenue trend.

    Budget/projected cycles (currently only 2023-2026) are rendered with
    a lighter shade and a distinct label, so the chart never implies more
    certainty than the underlying data actually has.
    """
    fig, ax = plt.subplots(figsize=(9, 5.5))

    labels = trend["cycle_id"]
    values = trend["marketing_revenue_usd_millions"]
    is_budget = trend["is_budget_projection"]

    bar_colors = ["#0B3D91" if not b else "#6699CC" for b in is_budget]
    bars = ax.bar(labels, values, color=bar_colors, width=0.6, zorder=3)

    for bar, val, budget in zip(bars, values, is_budget):
        label = f"${val:,.0f}M" + (" (budget)" if budget else "")
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + max(values) * 0.02,
            label,
            ha="center",
            fontsize=9,
            fontweight="bold",
        )

    ax.set_title(
        "FIFA Marketing Rights Revenue by Commercial Cycle",
        fontsize=14,
        fontweight="bold",
        pad=15,
    )
    ax.set_ylabel("Marketing Revenue (USD Millions)", fontsize=10)
    ax.set_xlabel("FIFA Commercial Cycle", fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", linestyle="--", alpha=0.3, zorder=0)
    ax.set_ylim(0, max(values) * 1.15)

    fig.text(
        0.01, -0.02,
        "Source: FIFA official financial disclosures. Lighter bar = forward-looking "
        "budget figure, not yet confirmed as final audited revenue.",
        fontsize=7.5, color="#555555", ha="left",
    )

    plt.tight_layout()
    plt.savefig(save_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved revenue trend chart -> {save_path}")


# --------------------------------------------------------------
# 3. Tier composition (real 2026 roster)
# --------------------------------------------------------------
def build_tier_composition(tables: dict[str, pd.DataFrame], cycle_id: str = "2023-2026") -> pd.DataFrame:
    assignments = tables["fact_sponsor_tier_assignments"]
    orgs = tables["dim_organizations"]
    tiers = tables["dim_partnership_tiers"]

    comp = (
        assignments[assignments["cycle_id"] == cycle_id]
        .merge(orgs, on="org_id", how="left")
        .merge(tiers, on="tier_id", how="left")
        .sort_values(["tier_id", "org_name"])
    )
    return comp[["tier_name", "org_name", "industry", "org_type", "source_note"]]


# --------------------------------------------------------------
# 4. Cross-tier category overlap (real finding, not synthetic)
# --------------------------------------------------------------
def find_category_overlaps(tables: dict[str, pd.DataFrame], cycle_id: str = "2023-2026") -> pd.DataFrame:
    assignments = tables["fact_sponsor_tier_assignments"]
    orgs = tables["dim_organizations"]
    tiers = tables["dim_partnership_tiers"]

    cycle_data = assignments[assignments["cycle_id"] == cycle_id].merge(
        orgs, on="org_id", how="left"
    ).merge(tiers, on="tier_id", how="left")

    merged = cycle_data.merge(cycle_data, on="industry", suffixes=("_a", "_b"))
    overlaps = merged[merged["tier_id_a"] < merged["tier_id_b"]]

    return overlaps[
        ["industry", "org_name_a", "tier_name_a", "org_name_b", "tier_name_b"]
    ].rename(
        columns={
            "org_name_a": "higher_tier_org",
            "tier_name_a": "higher_tier",
            "org_name_b": "lower_tier_org",
            "tier_name_b": "lower_tier",
        }
    ).sort_values("industry")


# --------------------------------------------------------------
# Main
# --------------------------------------------------------------
def main():
    tables = load_all_tables()

    print("\n" + "=" * 70)
    print("1. FIFA MARKETING REVENUE TREND (real, sourced, cycle-comparable)")
    print("=" * 70)
    trend = build_revenue_trend(tables)
    print(trend[["cycle_id", "host_countries", "marketing_revenue_usd_millions",
                 "revenue_growth_pct", "is_budget_projection"]].to_string(index=False))
    plot_revenue_trend(trend, OUTPUT_DIR / "fifa_revenue_trend.png")

    print("\n" + "=" * 70)
    print("2. 2026 SPONSOR TIER COMPOSITION (confirmed roster)")
    print("=" * 70)
    composition = build_tier_composition(tables)
    print(composition.to_string(index=False))

    print("\n" + "=" * 70)
    print("3. CROSS-TIER CATEGORY OVERLAPS (real roster, same industry, different tier)")
    print("=" * 70)
    overlaps = find_category_overlaps(tables)
    if overlaps.empty:
        print("No cross-tier category overlaps found.")
    else:
        print(overlaps.to_string(index=False))

    # Persist intermediate results for the Streamlit app to reuse directly,
    # so the dashboard doesn't have to recompute these joins itself.
    trend.to_csv(OUTPUT_DIR / "revenue_trend_computed.csv", index=False)
    composition.to_csv(OUTPUT_DIR / "tier_composition_2026.csv", index=False)
    overlaps.to_csv(OUTPUT_DIR / "category_overlaps_2026.csv", index=False)
    print(
        f"\nSaved computed tables to {OUTPUT_DIR}/ for reuse in the Streamlit dashboard.")


if __name__ == "__main__":
    main()
