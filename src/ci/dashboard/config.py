"""Dashboard configuration: paths, palette, pages, copy."""
from __future__ import annotations

from ci.config import DB_PATH, DOCS_DIR, REPO_ROOT

MODELS_DIR = REPO_ROOT / "models"
REPORTS_DIR = REPO_ROOT / "reports"

APP_TITLE = "Customer Intelligence"
APP_SUBTITLE = "Customer analytics, retention and churn intelligence"
DATASET_NAME = "theLook eCommerce"

SYNTHETIC_NOTE = (
    "Synthetic dataset (theLook eCommerce by Looker). Values are illustrative and "
    "denominated in USD — not real customer behaviour."
)
CHURN_WARNING = (
    "Experimental 90-day inactivity proxy. Weak predictive performance. "
    "Not validated for real-world customer decisions."
)

CURRENCY = "$"

# Ordered navigation: (key, label, one-line description)
PAGES: list[tuple[str, str, str]] = [
    ("overview", "Executive Overview", "Headline KPIs and business summary"),
    ("revenue", "Revenue Analytics", "Gross, returns, cancellations and net revenue"),
    ("customers", "Customer Intelligence", "RFM segments, frequency and value"),
    ("retention", "Retention & Cohorts", "Cohort retention and repeat purchase"),
    ("products", "Product Analytics", "Products, categories and margin"),
    ("geography", "Geography & Acquisition", "Countries, channels and acquisition"),
    ("churn", "Churn Model Lab", "Model cards, metrics and honest limitations"),
    ("quality", "Data Quality & Method", "Provenance, validation and methodology"),
]

# Restrained enterprise palette.
COLORS = {
    "navy": "#0B1220",
    "navy_soft": "#111C31",
    "sidebar_text": "#CBD5E1",
    "sidebar_muted": "#7C8AA5",
    "bg": "#F8FAFC",
    "card": "#FFFFFF",
    "border": "#E2E8F0",
    "text": "#0F172A",
    "muted": "#64748B",
    "accent": "#2563EB",
    "accent_soft": "#DBEAFE",
    "positive": "#0E9F6E",
    "negative": "#E02424",
    "warning": "#B45309",
    "warning_bg": "#FEF3C7",
}

CHART_COLORWAY = [
    "#2563EB", "#0EA5E9", "#14B8A6", "#F59E0B",
    "#EF4444", "#8B5CF6", "#64748B", "#10B981",
]

SEGMENT_DESCRIPTIONS = {
    "Champions": "Recent, frequent, high spend — your best customers.",
    "Loyal Customers": "Consistent repeat buyers with solid value.",
    "Potential Loyalists": "Recent and reasonably frequent; room to grow.",
    "New Customers": "Recent single purchase — early relationship.",
    "Promising": "Recent but low frequency so far.",
    "Need Attention": "Mid-tier recency and frequency.",
    "At Risk": "Previously frequent, now less recent.",
    "Cant Lose Them": "High-value but inactive — win-back priority.",
    "Hibernating": "Low recency and low frequency.",
    "Lost": "Long inactive with low frequency.",
    "Never Purchased": "Signed up but no qualifying order.",
}

SEGMENT_ORDER = [
    "Champions", "Loyal Customers", "Potential Loyalists", "New Customers",
    "Promising", "Need Attention", "At Risk", "Cant Lose Them",
    "Hibernating", "Lost",
]

DATASET_TABLE_ORDER = [
    "distribution_centers", "products", "users", "orders",
    "order_items", "inventory_items",
]