# 🛒 Shopify E-Commerce Data Analysis

A end-to-end data analysis project simulating a real-world Shopify store with **1,200 customers**, **80 products**, and **~5,000 orders** across 3 years (2022–2024).

---

## 📌 Project Highlights

| Metric | Value |
|---|---|
| Gross Revenue | $3.58M |
| Total Orders | 4,657 |
| Avg Order Value | $769.54 |
| Unique Buyers | 1,137 |
| Revenue / Customer | $3,151.95 |
| Refund Rate | 8.0% |

---

## 🗂️ Project Structure

```
shopify_analysis/
│
├── data/
│   ├── shopify.db          # SQLite database (all 4 tables)
│   ├── customers.csv
│   ├── orders.csv
│   ├── products.csv
│   └── line_items.csv
│
├── sql/
│   └── shopify_analysis.sql   # All SQL queries (7 analyses)
│
├── visuals/
│   ├── 01_monthly_revenue.png
│   ├── 02_category_performance.png
│   ├── 03_rfm_segmentation.png
│   ├── 04_cohort_retention.png
│   ├── 05_channel_analysis.png
│   ├── 06_top_products.png
│   └── 07_executive_dashboard.png
│
├── analysis.py         # Full analysis + visualizations
├── requirements.txt
└── README.md
```

---

## 🔍 Analyses Performed

### 1. Revenue Trend Analysis (SQL + Python)
- Monthly gross revenue with 3-month moving average
- Order volume over time
- Year-over-year comparison

### 2. Category Performance (SQL + Python)
- Revenue and units sold by product category
- Gross margin % per category
- COGS breakdown

### 3. RFM Customer Segmentation (SQL + Python)
- Recency / Frequency / Monetary scoring
- Customer segments: Champions, Loyal, At-Risk, Lost, etc.
- Scatter plot of recency vs. LTV per segment

### 4. Cohort Retention Analysis (SQL + Python)
- Monthly cohort heatmap (retention % by months since first purchase)
- Identifies drop-off patterns across customer groups

### 5. Acquisition Channel Analysis (SQL + Python)
- Customers acquired, total revenue, LTV, and orders per customer by channel
- Channels: Organic Search, Paid Social, Email, Direct, Referral

### 6. Top Products (SQL + Python)
- Top 12 products by revenue
- Average discount rate per product
- Color-coded by category

### 7. Executive KPI Dashboard
- All-in-one snapshot: revenue, AOV, buyers, LTV, refund rate
- Regional revenue pie chart
- Monthly revenue trend

---

## 🛠️ Tech Stack

| Tool | Purpose |
|---|---|
| **Python 3.12** | Core language |
| **pandas** | Data manipulation |
| **numpy** | Numerical operations |
| **matplotlib / seaborn** | Visualizations |
| **SQLite** | SQL analysis engine |
| **SQL** | Aggregations, CTEs, window functions |

**SQL Concepts Used:** CTEs, `NTILE()`, `julianday()`, aggregate functions, multi-table JOINs, `CASE WHEN`, subqueries, cohort analysis

---

## 🚀 How to Run

```bash
# 1. Clone the repo
git clone https://github.com/yourusername/shopify-analysis.git
cd shopify-analysis

# 2. Install dependencies
pip install -r requirements.txt

# 3. Generate synthetic data
python generate_data.py

# 4. Run full analysis + generate charts
python analysis.py

# 5. Explore SQL queries independently
sqlite3 data/shopify.db < sql/shopify_analysis.sql
```

---

## 📊 Sample Visuals

### Executive Dashboard
![Dashboard](visuals/07_executive_dashboard.png)

### Cohort Retention Heatmap
![Cohort](visuals/04_cohort_retention.png)

### RFM Segmentation
![RFM](visuals/03_rfm_segmentation.png)

---

## 💡 Key Insights

1. **Electronics** drives the highest revenue per order, while **Apparel** leads in volume
2. **Email channel** customers have the highest LTV ($3,400+) despite lower acquisition volume
3. Cohort retention drops sharply after month 1 (~15% by month 3), suggesting a loyalty program could add value
4. **Champions segment** (top RFM) represents ~12% of customers but over 30% of revenue
5. Refund rates are highest in Electronics — a signal to review return policies for that category

