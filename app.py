"""
World Cup 2026 Sponsorship Analytics — single-page narrative dashboard
=========================================================================
Requires .streamlit/config.toml (in the same project) to force Streamlit's
own theme to light — without it, native widgets (tables, tabs) can render
dark regardless of custom CSS, causing the black-table / invisible-text
issues seen in earlier versions.

CHANGELOG (this revision):
  - Fixed a data-labeling bug: the $9,000M "market context" figure was
    mislabeled as host-city-specific. It's actually the all-of-North-America
    denominator; host cities are "nearly half" of it (~$4.5B). See the
    corresponding SQL fix for fact_host_city_sponsorship_investment.
  - Section titles rewritten to state the finding, not just the topic,
    so the page reads correctly even skimmed section-by-section.
  - KPI cards and market-context rows now label context vs. host-city-
    specific figures explicitly, so no number can be misread as scoped
    to host cities when it isn't.
"""

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

DATA_DIR = Path(__file__).resolve().parent

st.set_page_config(
    page_title="World Cup 2026 Sponsorship Analytics",
    page_icon="favicon.ico",   # was: page_icon="⚽"
    layout="wide",
    initial_sidebar_state="collapsed",
)

INK = "#111827"
SUBTLE = "#6B7280"
BORDER = "#E5E7EB"
PANEL_BG = "#FFFFFF"
ACCENT_BLUE = "#3B5BA5"
ACCENT_GREEN = "#2F8F6B"
ACCENT_GOLD = "#B08A3E"
ACCENT_RED = "#9B4A56"

CSS = f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
    html, body, [class*="css"] {{ font-family: 'Inter', sans-serif !important; }}

    .panel {{
        background: {PANEL_BG}; border: 1px solid {BORDER}; border-radius: 10px;
        padding: 1.4rem 1.6rem; box-shadow: 0 1px 2px rgba(16,24,40,0.05); margin-bottom: 1.3rem;
    }}
    .panel-title {{ font-size: 1.1rem; font-weight: 700; color: {INK}; margin-bottom: 0.4rem; }}
    .panel-intro {{ font-size: 0.9rem; color: {SUBTLE}; margin-bottom: 1rem; line-height: 1.5; }}

    .kpi-card {{
        background: {PANEL_BG}; border: 1px solid {BORDER}; border-radius: 10px;
        padding: 1rem 1.2rem; box-shadow: 0 1px 2px rgba(16,24,40,0.05);
    }}
    .kpi-label {{ color: {SUBTLE}; font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.05em; font-weight: 600; margin-bottom: 0.3rem; }}
    .kpi-value {{ font-size: 1.6rem; font-weight: 700; color: {INK}; }}
    .kpi-delta {{ font-size: 0.78rem; font-weight: 500; margin-top: 0.25rem; }}

    .source-note {{ font-size: 0.75rem; color: {SUBTLE}; font-style: italic; margin-top: 0.6rem; }}
    .reading-note {{
        background: #F5F6F8; border-radius: 8px; padding: 0.75rem 1rem;
        font-size: 0.87rem; color: {INK}; margin-top: 0.7rem; line-height: 1.5;
    }}

    .context-list {{ margin-top: 0.3rem; }}
    .context-row {{
        display: flex; justify-content: space-between; align-items: baseline;
        font-size: 0.9rem; color: {INK}; padding: 0.6rem 0; border-bottom: 1px solid {BORDER};
    }}
    .context-row .label {{ flex: 1; padding-right: 1rem; color: {INK}; }}
    .context-row .value {{ font-weight: 700; white-space: nowrap; color: {ACCENT_BLUE}; }}
    .context-row.is-context .label {{ color: {SUBTLE}; font-style: italic; }}
    .context-row.is-context .value {{ color: {SUBTLE}; }}

    .roster-table {{ width: 100%; border-collapse: collapse; font-size: 0.88rem; }}
    .roster-table th {{
        text-align: left; color: {SUBTLE}; font-size: 0.72rem; text-transform: uppercase;
        letter-spacing: 0.04em; border-bottom: 1px solid {BORDER}; padding: 0.5rem 0.6rem;
    }}
    .roster-table td {{ padding: 0.55rem 0.6rem; border-bottom: 1px solid {BORDER}; color: {INK}; }}
    .roster-table tr:last-child td {{ border-bottom: none; }}
    .tier-badge {{
        display: inline-block; padding: 0.2rem 0.6rem; border-radius: 999px;
        font-size: 0.72rem; font-weight: 600; margin: 1.4rem 0 0.6rem 0;
    }}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

PLOTLY_CONFIG = {"displayModeBar": False}


def chart_layout(fig, height=360):
    fig.update_layout(
        height=height, margin=dict(t=20, b=20, l=10, r=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color=INK, size=12),
        xaxis=dict(gridcolor=BORDER, showgrid=False, zeroline=False),
        yaxis=dict(gridcolor=BORDER, showgrid=True, zeroline=False),
        showlegend=False,
    )
    return fig


def kpi_card(label, value, delta, color):
    st.markdown(
        f"""<div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            <div class="kpi-delta" style="color:{color};">{delta}</div>
        </div>""",
        unsafe_allow_html=True,
    )


def panel_open(title, intro=None):
    html = f'<div class="panel"><div class="panel-title">{title}</div>'
    if intro:
        html += f'<div class="panel-intro">{intro}</div>'
    st.markdown(html, unsafe_allow_html=True)


def panel_close():
    st.markdown("</div>", unsafe_allow_html=True)


def source_note(text):
    st.markdown(
        f'<p class="source-note">Source: {text}</p>', unsafe_allow_html=True)


def reading_note(text):
    st.markdown(
        f'<div class="reading-note">{text}</div>', unsafe_allow_html=True)


def roster_table(df: pd.DataFrame):
    rows = "".join(
        f"<tr><td>{r.org_name}</td><td>{r.industry}</td><td>{r.org_type}</td></tr>"
        for r in df.itertuples()
    )
    st.markdown(
        f"""<table class="roster-table">
            <tr><th>Organization</th><th>Industry</th><th>Type</th></tr>
            {rows}
        </table>""",
        unsafe_allow_html=True,
    )


# ----------------------------------------------------------------
# Data
# ----------------------------------------------------------------
@st.cache_data
def load_csv(name):
    df = pd.read_csv(DATA_DIR / f"{name}.csv")
    df.columns = [c.lower() for c in df.columns]
    return df


@st.cache_data
def load_all():
    return {k: load_csv(v) for k, v in {
        "tiers": "dim_partnership_tiers", "cycles": "dim_tournament_cycle",
        "venues": "dim_venues", "orgs": "dim_organizations",
        "fifa_revenue": "fact_fifa_marketing_revenue",
        "tier_assignments": "fact_sponsor_tier_assignments",
        "ussf_revenue": "fact_ussf_annual_revenue",
        "host_city": "fact_host_city_sponsorship_investment",
    }.items()}


try:
    data = load_all()
except FileNotFoundError as e:
    st.error(
        f"Missing data file: {e}. Ensure all 8 CSVs are in this directory.")
    st.stop()

fifa_trend = data["fifa_revenue"].merge(
    data["cycles"], on="cycle_id", how="left").sort_values("cycle_start_year")
tier_comp = (
    data["tier_assignments"][data["tier_assignments"]["cycle_id"] == "2023-2026"]
    .merge(data["orgs"], on="org_id", how="left")
    .merge(data["tiers"], on="tier_id", how="left")
)
ussf = data["ussf_revenue"].sort_values("fiscal_year")
host_city_specific = data["host_city"][data["host_city"]
                                       ["metric_type"] == "city_specific"]
host_city_context = data["host_city"][data["host_city"]
                                      ["metric_type"] == "market_context"]
host_city_aggregate = data["host_city"][data["host_city"]
                                        ["metric_type"] == "aggregate_all_hosts"]

# ================================================================
# HEADER — native st.title, guaranteed to render regardless of theme
# ================================================================
st.title("World Cup 2026 Sponsorship Analytics")
st.write(
    "A defensible view of sponsorship revenue trends of the 2026 tournament, built entirely on "
    "public data."
)

st.markdown(
    "**The story:** FIFA's own revenue growth decelerated for four straight commercial "
    "cycles, then sharply reaccelerated for 2023-26, and that reacceleration shows up independently "
    "in USSF's own financials and in real host-city sponsorship investment data. Three separate sources, "
    "one consistent signal."
)
st.write("")

# ================================================================
# KPI row
# ================================================================
latest_fifa = fifa_trend.iloc[-1]
latest_ussf = ussf.iloc[-1]
prior_ussf = ussf.iloc[-2]
ussf_total_growth = ((latest_ussf["total_revenue_usd"] -
                     prior_ussf["total_revenue_usd"]) / prior_ussf["total_revenue_usd"]) * 100

c1, c2, c3, c4 = st.columns(4)
with c1:
    kpi_card("FIFA Marketing Revenue · 2023-26", f"${latest_fifa['marketing_revenue_usd_millions']:,.0f}M",
             "Budget figure, not final", ACCENT_GOLD)
with c2:
    kpi_card("USSF Total Revenue · FY2025", f"${latest_ussf['total_revenue_usd']/1_000_000:,.1f}M",
             f"↑ {ussf_total_growth:.0f}% YoY (total revenue)", ACCENT_BLUE)
with c3:
    kpi_card("USSF Sponsorship Revenue · FY2025", "$121.1M",
             "↑ 19% YoY (sponsorship only)", ACCENT_GREEN)
with c4:
    kpi_card("New Host-City Sponsorship $ · Past Year", f"${host_city_aggregate['value_usd_millions'].iloc[0]:,.0f}M",
             "All 2026 host cities, US/Canada", ACCENT_RED)

st.write("")

# ================================================================
# SECTION 1 — FIFA revenue trend
# ================================================================
panel_open(
    "1. FIFA's Marketing Revenue Reaccelerated After Four Cycles of Deceleration",
    "Six commercial cycles of FIFA marketing revenue (2003–2026). The data below verifies this baseline trend against independent market signals.",
)
fig1 = go.Figure()
colors = [
    ACCENT_GOLD if b else ACCENT_BLUE for b in fifa_trend["is_budget_projection"]]
fig1.add_trace(go.Bar(
    x=fifa_trend["cycle_id"], y=fifa_trend["marketing_revenue_usd_millions"],
    marker=dict(color=colors, line=dict(width=0)),
    text=[f"${v:,.0f}M" + (" (budget)" if b else "") for v, b in
          zip(fifa_trend["marketing_revenue_usd_millions"], fifa_trend["is_budget_projection"])],
    textposition="outside", textfont=dict(color=INK, size=11),
))
fig1 = chart_layout(fig1)
fig1.update_layout(yaxis_title="Revenue (USD Millions)")
st.plotly_chart(fig1, width="stretch", config=PLOTLY_CONFIG)
source_note("FIFA official financial disclosures. Gold bar = forward-looking budget figure, not yet confirmed as final audited revenue.")
reading_note(
    "Growth decelerated for four straight cycles (50% → 31% → 19% → 8%), then reaccelerated to a "
    "budgeted 50% for 2023-2026 — coinciding with the expanded 48-team, 104-match format and a shift "
    "toward fewer, larger sponsorship packages."
)
panel_close()

# ================================================================
# SECTION 2 — USSF momentum
# ================================================================
panel_open(
    "2. USSF's Own Books Confirm It: Revenue Just Hit an 8-Year High",
    "If FIFA's reacceleration is real, it should show up independently in a host federation's own financials. It does.",
)
fig2 = go.Figure()
fig2.add_trace(go.Scatter(
    x=ussf["fiscal_year"], y=ussf["total_revenue_usd"] / 1_000_000,
    mode="lines+markers", line=dict(color=ACCENT_GREEN, width=2.5),
    marker=dict(size=7, color=ACCENT_GREEN), fill="tozeroy", fillcolor="rgba(47,143,107,0.08)",
))
fig2 = chart_layout(fig2)
fig2.update_layout(yaxis_title="Revenue (USD Millions)")
st.plotly_chart(fig2, width="stretch", config=PLOTLY_CONFIG)
source_note("USSF annual financial reports, as reported by Goal.com (Oct 2025). USSF's fiscal year runs April–March, so FY2025 ended March 2025.")
reading_note(
    "Total revenue dipped to $61.2M in FY2021 (COVID-affected), then climbed steadily to $263.7M in "
    "FY2025 — the highest in eight years, behind only the Copa América-boosted FY2017. Sponsorship-specific "
    "revenue rose 19% YoY to $121.1M, driven by new deals (Home Depot, Bank of America, Henkel, Jim Beam, "
    "Haleon) signed ahead of hosting."
)
panel_close()

# ================================================================
# SECTION 3 — Host-city investment
# ================================================================
panel_open(
    "3. Host Cities Are Already Cashing In — $725M in New Sponsorship, Concentrated in 3 Markets",
    "The same pre-tournament momentum shows up at the city level, in independently-sourced market research.",
)
col_a, col_b = st.columns([3, 2])
with col_a:
    fig3 = go.Figure()
    fig3.add_trace(go.Bar(
        x=host_city_specific["city_name"], y=host_city_specific["value_usd_millions"],
        marker=dict(color=ACCENT_GREEN, line=dict(width=0)),
        text=[f"${v:,.0f}M" for v in host_city_specific["value_usd_millions"]],
        textposition="outside", textfont=dict(color=INK, size=11),
    ))
    fig3 = chart_layout(fig3, height=320)
    fig3.update_layout(yaxis_title="New Sponsorship Investment (USD Millions)")
    st.plotly_chart(fig3, width="stretch", config=PLOTLY_CONFIG)
    source_note(
        "SponsorUnited 2025 Markets Report, via Goal.com (Oct 2025). Only these 3 of 16 host cities "
        "have disclosed city-specific figures."
    )
with col_b:
    st.markdown('<div style="font-weight:700; margin-bottom:0.3rem;">Market context</div>',
                unsafe_allow_html=True)
    rows_html = ""
    for r in host_city_context.itertuples():
        is_context = "north american" in r.metric_label.lower(
        ) and "all cities" in r.metric_label.lower()
        row_class = "context-row is-context" if is_context else "context-row"
        value = f"{r.value_pct:.0f}%" if pd.notna(
            r.value_pct) else f"${r.value_usd_millions:,.0f}M"
        rows_html += (
            f'<div class="{row_class}"><span class="label">{r.metric_label}</span>'
            f'<span class="value">{value}</span></div>'
        )
    st.markdown(
        f'<div class="context-list">{rows_html}</div>', unsafe_allow_html=True)
    st.markdown(
        '<p class="source-note">Host cities are "nearly half" of the North American total — '
        'the two figures are not directly additive scopes.</p>',
        unsafe_allow_html=True,
    )
panel_close()

# ================================================================
# SECTION 4 — Sponsor roster
# ================================================================
panel_open("4. The Confirmed 2026 Sponsor Roster — 21 Organizations Across 3 Tiers",
           "The full, verified sponsor roster, tier by tier.")
for tier_name, color in [("FIFA Partner", ACCENT_BLUE), ("World Cup Sponsor", ACCENT_GREEN), ("Regional Supporter", ACCENT_GOLD)]:
    tier_orgs = tier_comp[tier_comp["tier_name"] ==
                          tier_name][["org_name", "industry", "org_type"]]
    st.markdown(
        f'<span class="tier-badge" style="background:{color}22; color:{color};">{tier_name} · {len(tier_orgs)} organizations</span>',
        unsafe_allow_html=True,
    )
    roster_table(tier_orgs)
panel_close()

# ================================================================
# Closing
# ================================================================
st.markdown(
    "**Bottom line:** Three independent data sources, FIFA's own disclosures, USSF's federal financials, "
    "and third-party market research, all point the same direction ahead of 2026. Whether that momentum "
    "holds or fades after the tournament is the open question worth tracking starting now."
)
source_note("Built entirely on verified public data: FIFA official financial disclosures, USSF annual financial reports, and the SponsorUnited 2025 Markets Report.")
