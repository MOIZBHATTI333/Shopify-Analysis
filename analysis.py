import sqlite3
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import seaborn as sns
from pathlib import Path
import warnings
warnings.filterwarnings("ignore")

# ── Style ────────────────────────────────────────────────────────────────────
PALETTE   = ["#5B8FF9", "#61DDAA", "#F6BD16", "#E86452", "#9661BC",
             "#6DC8EC", "#FF9D4D", "#86C5DA"]
BG        = "#F8F9FA"
GRID_CLR  = "#E0E0E0"
TEXT_CLR  = "#2D2D2D"
ACCENT    = "#5B8FF9"

sns.set_theme(style="whitegrid", font_scale=1.1)
plt.rcParams.update({
    "figure.facecolor":  BG,
    "axes.facecolor":    BG,
    "axes.edgecolor":    GRID_CLR,
    "axes.labelcolor":   TEXT_CLR,
    "xtick.color":       TEXT_CLR,
    "ytick.color":       TEXT_CLR,
    "text.color":        TEXT_CLR,
    "font.family":       "DejaVu Sans",
    "axes.spines.top":   False,
    "axes.spines.right": False,
})

OUT = Path("visuals")
OUT.mkdir(exist_ok=True)

# ── DB Connection ─────────────────────────────────────────────────────────────
conn = sqlite3.connect("data/shopify.db")

def q(sql: str) -> pd.DataFrame:
    return pd.read_sql_query(sql, conn)

print("=" * 60)
print("  SHOPIFY E-COMMERCE ANALYSIS")
print("=" * 60)


# ════════════════════════════════════════════════════════════════
# 1. MONTHLY REVENUE TREND
# ════════════════════════════════════════════════════════════════
print("\n[1/7] Monthly Revenue Trend …")

monthly = q("""
    SELECT strftime('%Y-%m', order_date) AS month,
           COUNT(*)                      AS orders,
           ROUND(SUM(total), 2)          AS revenue,
           ROUND(AVG(total), 2)          AS aov
    FROM   orders
    WHERE  status = 'completed'
    GROUP BY 1 ORDER BY 1
""")
monthly["month_dt"] = pd.to_datetime(monthly["month"])
monthly["revenue_12ma"] = monthly["revenue"].rolling(3, min_periods=1).mean()

fig, axes = plt.subplots(2, 1, figsize=(14, 9), sharex=True,
                         gridspec_kw={"height_ratios": [3, 1]})
fig.suptitle("Monthly Revenue Performance (2022–2024)",
             fontsize=16, fontweight="bold", y=1.01)

ax = axes[0]
ax.fill_between(monthly["month_dt"], monthly["revenue"],
                alpha=0.18, color=ACCENT)
ax.plot(monthly["month_dt"], monthly["revenue"],
        marker="o", markersize=4, linewidth=1.8,
        color=ACCENT, label="Monthly Revenue")
ax.plot(monthly["month_dt"], monthly["revenue_12ma"],
        linewidth=2.5, linestyle="--",
        color="#E86452", label="3-Month Moving Avg")
ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"${x:,.0f}"))
ax.set_ylabel("Revenue (USD)")
ax.legend(framealpha=0)
ax.set_title("Gross Revenue", fontsize=12, pad=8)

ax2 = axes[1]
ax2.bar(monthly["month_dt"], monthly["orders"],
        color=PALETTE[1], alpha=0.8, width=20)
ax2.set_ylabel("Orders")
ax2.set_xlabel("Month")
ax2.set_title("Order Volume", fontsize=12, pad=8)

plt.tight_layout()
plt.savefig(OUT / "01_monthly_revenue.png", dpi=150, bbox_inches="tight")
plt.close()
print("   ✓ Saved: 01_monthly_revenue.png")


# ════════════════════════════════════════════════════════════════
# 2. CATEGORY REVENUE & MARGIN
# ════════════════════════════════════════════════════════════════
print("[2/7] Category Performance …")

cat = q("""
    SELECT p.category,
           ROUND(SUM(li.line_total), 2)                           AS revenue,
           ROUND(SUM(li.quantity * p.cost), 2)                    AS cogs,
           ROUND((SUM(li.line_total)-SUM(li.quantity*p.cost))
                 /SUM(li.line_total)*100,1)                       AS margin_pct,
           SUM(li.quantity)                                        AS units
    FROM line_items li
    JOIN orders   o ON li.order_id   = o.order_id
    JOIN products p ON li.product_id = p.product_id
    WHERE o.status='completed'
    GROUP BY 1 ORDER BY revenue DESC
""")

fig, axes = plt.subplots(1, 2, figsize=(14, 6))
fig.suptitle("Category Revenue & Profit Margin", fontsize=16, fontweight="bold")

# Bar: revenue
bars = axes[0].barh(cat["category"], cat["revenue"] / 1e3,
                    color=PALETTE[:len(cat)], edgecolor="white", linewidth=0.5)
axes[0].bar_label(bars, fmt="$%.0fK", padding=4, fontsize=10)
axes[0].set_xlabel("Revenue (USD Thousands)")
axes[0].set_title("Revenue by Category")
axes[0].invert_yaxis()

# Bar: margin
bars2 = axes[1].barh(cat["category"], cat["margin_pct"],
                     color=PALETTE[:len(cat)], edgecolor="white")
axes[1].bar_label(bars2, fmt="%.1f%%", padding=4, fontsize=10)
axes[1].set_xlabel("Gross Margin %")
axes[1].set_title("Profit Margin by Category")
axes[1].invert_yaxis()
axes[1].axvline(cat["margin_pct"].mean(), color="#E86452",
                linestyle="--", linewidth=1.5, label=f"Avg {cat['margin_pct'].mean():.1f}%")
axes[1].legend(framealpha=0)

plt.tight_layout()
plt.savefig(OUT / "02_category_performance.png", dpi=150, bbox_inches="tight")
plt.close()
print("   ✓ Saved: 02_category_performance.png")


# ════════════════════════════════════════════════════════════════
# 3. RFM CUSTOMER SEGMENTATION
# ════════════════════════════════════════════════════════════════
print("[3/7] RFM Customer Segmentation …")

rfm_raw = q("""
    SELECT c.customer_id,
           CAST(julianday('2025-01-01')-julianday(MAX(o.order_date)) AS INTEGER) AS recency,
           COUNT(DISTINCT o.order_id)   AS frequency,
           ROUND(SUM(o.total),2)        AS monetary
    FROM customers c
    JOIN orders o ON c.customer_id=o.customer_id
    WHERE o.status='completed'
    GROUP BY c.customer_id
""")

# Score
for col, asc in [("recency", True), ("frequency", False), ("monetary", False)]:
    label = col[0].upper() + "_score"
    ranked = rfm_raw[col].rank(method="first", ascending=asc)
    rfm_raw[label] = pd.cut(ranked, bins=5, labels=[1,2,3,4,5]).astype(int)

def segment(r):
    R, F = r["R_score"], r["F_score"]
    if R >= 4 and F >= 4:   return "Champions"
    if R >= 3 and F >= 3:   return "Loyal"
    if R >= 4 and F <= 2:   return "Recent"
    if R <= 2 and F >= 3:   return "At-Risk"
    if R == 1:               return "Lost"
    return "Potential Loyalist"

rfm_raw["segment"] = rfm_raw.apply(segment, axis=1)

seg_summary = (rfm_raw.groupby("segment")
               .agg(customers=("customer_id","count"),
                    avg_ltv=("monetary","mean"),
                    total_revenue=("monetary","sum"))
               .reset_index()
               .sort_values("total_revenue", ascending=False))

seg_clrs = {"Champions":"#5B8FF9","Loyal":"#61DDAA","Potential Loyalist":"#F6BD16",
            "Recent":"#9661BC","At-Risk":"#E86452","Lost":"#AAAAAA"}

fig, axes = plt.subplots(1, 2, figsize=(14, 6))
fig.suptitle("RFM Customer Segmentation", fontsize=16, fontweight="bold")

# Pie
colors = [seg_clrs.get(s, PALETTE[i]) for i, s in enumerate(seg_summary["segment"])]
wedges, texts, autotexts = axes[0].pie(
    seg_summary["customers"], labels=seg_summary["segment"],
    colors=colors, autopct="%1.1f%%", startangle=140,
    wedgeprops={"edgecolor":"white","linewidth":1.5})
for at in autotexts: at.set_fontsize(9)
axes[0].set_title("Customer Distribution")

# Scatter: Recency vs Monetary coloured by segment
for seg, grp in rfm_raw.groupby("segment"):
    axes[1].scatter(grp["recency"], grp["monetary"],
                    alpha=0.45, s=30, label=seg,
                    color=seg_clrs.get(seg, "grey"))
axes[1].set_xlabel("Recency (days since last order)")
axes[1].set_ylabel("Customer LTV (USD)")
axes[1].set_title("Recency vs Customer LTV")
axes[1].yaxis.set_major_formatter(mticker.FuncFormatter(lambda x,_: f"${x:,.0f}"))
axes[1].legend(fontsize=9, framealpha=0.5)

plt.tight_layout()
plt.savefig(OUT / "03_rfm_segmentation.png", dpi=150, bbox_inches="tight")
plt.close()
print("   ✓ Saved: 03_rfm_segmentation.png")


# ════════════════════════════════════════════════════════════════
# 4. COHORT RETENTION HEATMAP
# ════════════════════════════════════════════════════════════════
print("[4/7] Cohort Retention …")

cohort_raw = q("""
    WITH first_order AS (
        SELECT customer_id, MIN(strftime('%Y-%m',order_date)) AS cohort
        FROM orders WHERE status='completed' GROUP BY 1
    ),
    joined AS (
        SELECT o.customer_id,
               fo.cohort,
               strftime('%Y-%m',o.order_date) AS order_month
        FROM orders o JOIN first_order fo ON o.customer_id=fo.customer_id
        WHERE o.status='completed'
    )
    SELECT cohort, order_month, COUNT(DISTINCT customer_id) AS customers
    FROM joined
    GROUP BY 1,2
""")

cohort_raw["cohort"]      = pd.to_datetime(cohort_raw["cohort"])
cohort_raw["order_month"] = pd.to_datetime(cohort_raw["order_month"])
cohort_raw["period"] = ((cohort_raw["order_month"].dt.year  - cohort_raw["cohort"].dt.year) * 12 +
                         (cohort_raw["order_month"].dt.month - cohort_raw["cohort"].dt.month))

pivot = cohort_raw.pivot_table(index="cohort", columns="period",
                               values="customers", aggfunc="sum")
cohort_sizes = pivot[0]
retention = pivot.divide(cohort_sizes, axis=0) * 100

# Limit to first 12 months and recent 18 cohorts
retention = retention.iloc[:, :12]
if len(retention) > 18:
    retention = retention.iloc[-18:]
retention.index = retention.index.strftime("%Y-%m")

fig, ax = plt.subplots(figsize=(14, 8))
sns.heatmap(retention, ax=ax, annot=True, fmt=".0f",
            cmap="Blues", linewidths=0.4,
            linecolor=BG, vmin=0, vmax=100,
            cbar_kws={"label": "Retention %", "shrink": 0.6})
ax.set_title("Monthly Cohort Retention Rate (%)",
             fontsize=16, fontweight="bold", pad=12)
ax.set_xlabel("Months Since First Purchase")
ax.set_ylabel("Cohort (First Purchase Month)")
plt.tight_layout()
plt.savefig(OUT / "04_cohort_retention.png", dpi=150, bbox_inches="tight")
plt.close()
print("   ✓ Saved: 04_cohort_retention.png")


# ════════════════════════════════════════════════════════════════
# 5. ACQUISITION CHANNEL ANALYSIS
# ════════════════════════════════════════════════════════════════
print("[5/7] Acquisition Channel Analysis …")

channel = q("""
    SELECT c.channel,
           COUNT(DISTINCT c.customer_id)                              AS customers,
           COUNT(DISTINCT o.order_id)                                 AS orders,
           ROUND(SUM(o.total),2)                                      AS revenue,
           ROUND(SUM(o.total)/COUNT(DISTINCT c.customer_id),2)        AS ltv,
           ROUND(COUNT(DISTINCT o.order_id)*1.0
                 /COUNT(DISTINCT c.customer_id),2)                    AS orders_per_cust
    FROM customers c
    LEFT JOIN orders o ON c.customer_id=o.customer_id AND o.status='completed'
    GROUP BY 1 ORDER BY ltv DESC
""")

fig, axes = plt.subplots(1, 3, figsize=(16, 6))
fig.suptitle("Acquisition Channel Performance", fontsize=16, fontweight="bold")

metrics = [("customers","Customers Acquired"),
           ("ltv","Avg Customer LTV (USD)"),
           ("orders_per_cust","Avg Orders / Customer")]

for ax, (col, label) in zip(axes, metrics):
    clrs = [PALETTE[i % len(PALETTE)] for i in range(len(channel))]
    bars = ax.bar(channel["channel"], channel[col], color=clrs,
                  edgecolor="white", linewidth=0.5)
    ax.bar_label(bars,
                 fmt="$%.0f" if "LTV" in label else "%.1f" if "Orders" in label else "%.0f",
                 padding=4, fontsize=9)
    ax.set_title(label, fontsize=11)
    ax.set_xticklabels(channel["channel"], rotation=30, ha="right", fontsize=9)
    ax.tick_params(axis="y", labelsize=9)
    if "LTV" in label:
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x,_: f"${x:,.0f}"))

plt.tight_layout()
plt.savefig(OUT / "05_channel_analysis.png", dpi=150, bbox_inches="tight")
plt.close()
print("   ✓ Saved: 05_channel_analysis.png")


# ════════════════════════════════════════════════════════════════
# 6. TOP PRODUCTS
# ════════════════════════════════════════════════════════════════
print("[6/7] Top Products …")

top_prod = q("""
    SELECT p.product_name, p.category,
           SUM(li.quantity)           AS units,
           ROUND(SUM(li.line_total),2) AS revenue,
           ROUND(AVG(li.discount_pct),1) AS avg_disc
    FROM line_items li
    JOIN orders   o ON li.order_id  =o.order_id
    JOIN products p ON li.product_id=p.product_id
    WHERE o.status='completed'
    GROUP BY p.product_id
    ORDER BY revenue DESC LIMIT 12
""")

fig, ax = plt.subplots(figsize=(12, 7))
cat_unique = top_prod["category"].unique()
cat_color  = {c: PALETTE[i] for i, c in enumerate(cat_unique)}
colors     = [cat_color[c] for c in top_prod["category"]]

bars = ax.barh(top_prod["product_name"], top_prod["revenue"] / 1e3,
               color=colors, edgecolor="white")
ax.bar_label(bars, fmt="$%.1fK", padding=4, fontsize=10)
ax.set_xlabel("Revenue (USD Thousands)")
ax.set_title("Top 12 Products by Revenue", fontsize=14, fontweight="bold")
ax.invert_yaxis()

# Legend
from matplotlib.patches import Patch
legend_elements = [Patch(facecolor=cat_color[c], label=c) for c in cat_unique]
ax.legend(handles=legend_elements, loc="lower right", framealpha=0.6)

plt.tight_layout()
plt.savefig(OUT / "06_top_products.png", dpi=150, bbox_inches="tight")
plt.close()
print("   ✓ Saved: 06_top_products.png")


# ════════════════════════════════════════════════════════════════
# 7. EXECUTIVE KPI DASHBOARD
# ════════════════════════════════════════════════════════════════
print("[7/7] Executive KPI Dashboard …")

kpi = q("""
    SELECT
        ROUND(SUM(o.total),2)                               AS gross_revenue,
        COUNT(DISTINCT o.order_id)                          AS total_orders,
        ROUND(AVG(o.total),2)                               AS aov,
        COUNT(DISTINCT o.customer_id)                       AS unique_buyers,
        ROUND(SUM(o.total)/COUNT(DISTINCT o.customer_id),2) AS revenue_per_customer,
        ROUND(SUM(CASE WHEN o.status='refunded' THEN 1.0 ELSE 0 END)
              /COUNT(*)*100,1)                              AS refund_rate
    FROM orders o
    WHERE o.status IN ('completed','refunded')
""").iloc[0]

region = q("""
    SELECT c.region, ROUND(SUM(o.total),2) AS revenue
    FROM customers c JOIN orders o ON c.customer_id=o.customer_id
    WHERE o.status='completed' GROUP BY 1 ORDER BY 2 DESC
""")

fig = plt.figure(figsize=(16, 10))
fig.suptitle("Shopify Store — Executive Dashboard (2022–2024)",
             fontsize=18, fontweight="bold", y=1.01)

gs = fig.add_gridspec(3, 4, hspace=0.55, wspace=0.45)

# ─ KPI Cards ─
kpi_data = [
    ("Gross Revenue",       f"${kpi['gross_revenue']/1e6:.2f}M", PALETTE[0]),
    ("Total Orders",        f"{kpi['total_orders']:,.0f}",        PALETTE[1]),
    ("Avg Order Value",     f"${kpi['aov']:.2f}",                PALETTE[2]),
    ("Unique Buyers",       f"{kpi['unique_buyers']:,.0f}",       PALETTE[3]),
    ("Revenue / Customer",  f"${kpi['revenue_per_customer']:.2f}",PALETTE[4]),
    ("Refund Rate",         f"{kpi['refund_rate']:.1f}%",         PALETTE[5]),
]
for i, (label, value, color) in enumerate(kpi_data):
    row, col = divmod(i, 3)
    ax_kpi = fig.add_subplot(gs[row, col])
    ax_kpi.set_facecolor(color)
    ax_kpi.text(0.5, 0.6, value, transform=ax_kpi.transAxes,
                ha="center", va="center", fontsize=20, fontweight="bold", color="white")
    ax_kpi.text(0.5, 0.18, label, transform=ax_kpi.transAxes,
                ha="center", va="center", fontsize=10, color="white", alpha=0.9)
    ax_kpi.set_xticks([]); ax_kpi.set_yticks([])
    for spine in ax_kpi.spines.values(): spine.set_visible(False)

# ─ Revenue line (right column) ─
ax_line = fig.add_subplot(gs[0, 3])
ax_line.plot(monthly["month_dt"], monthly["revenue"]/1e3,
             color=PALETTE[0], linewidth=2)
ax_line.fill_between(monthly["month_dt"], monthly["revenue"]/1e3,
                     alpha=0.15, color=PALETTE[0])
ax_line.set_title("Monthly Revenue (K)", fontsize=10)
ax_line.tick_params(labelsize=7)
ax_line.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x,_: f"${x:.0f}K"))
ax_line.set_xticks([])

# ─ Regional pie ─
ax_pie = fig.add_subplot(gs[1, 3])
ax_pie.pie(region["revenue"], labels=region["region"],
           colors=PALETTE[:len(region)],
           autopct="%1.0f%%", startangle=90,
           wedgeprops={"edgecolor":"white","linewidth":1.2},
           textprops={"fontsize":7})
ax_pie.set_title("Revenue by Region", fontsize=10)

# ─ Category bars (bottom full width) ─
ax_cat = fig.add_subplot(gs[2, :])
ax_cat.bar(cat["category"], cat["revenue"]/1e3,
           color=PALETTE[:len(cat)], edgecolor="white")
ax_cat.set_title("Revenue by Category (USD Thousands)", fontsize=11)
ax_cat.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x,_: f"${x:.0f}K"))
ax_cat.tick_params(axis="x", labelsize=10)

plt.savefig(OUT / "07_executive_dashboard.png", dpi=150, bbox_inches="tight")
plt.close()
print("   ✓ Saved: 07_executive_dashboard.png")


# ── Summary Print ─────────────────────────────────────────────────────────────
conn.close()
print("\n" + "=" * 60)
print("  ANALYSIS COMPLETE")
print("=" * 60)
print(f"\n  Gross Revenue       : ${kpi['gross_revenue']:>12,.2f}")
print(f"  Total Orders        : {kpi['total_orders']:>12,.0f}")
print(f"  Avg Order Value     : ${kpi['aov']:>12,.2f}")
print(f"  Unique Buyers       : {kpi['unique_buyers']:>12,.0f}")
print(f"  Revenue / Customer  : ${kpi['revenue_per_customer']:>12,.2f}")
print(f"  Refund Rate         : {kpi['refund_rate']:>11.1f}%")
print(f"\n  Visuals saved to    : visuals/")
print("=" * 60)
