"""Central configuration and reference master data for FinSight."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
STAGING_DIR = DATA_DIR / "staging"
PROCESSED_DIR = DATA_DIR / "processed"
DATABASE_DIR = BASE_DIR / "database"
DB_PATH = DATABASE_DIR / "finsight.duckdb"
SQL_DIR = BASE_DIR / "sql"
DOCS_DIR = BASE_DIR / "docs"
SCREENSHOTS_DIR = DOCS_DIR / "screenshots"
SUBMISSION_DIR = BASE_DIR / "submission"

RANDOM_SEED = 42
NUM_BASE_LOANS = 52_000
START_DATE = "2024-01-01"
END_DATE = "2026-06-30"
REPORTING_END_MONTH = "2026-06"

VALID_CHANNELS = ["UPI", "Cash", "Bank Transfer", "Debit Card"]
DIGITAL_CHANNELS = ["UPI", "Bank Transfer", "Debit Card"]

STATES = [
    {"state_name": "Rajasthan", "region": "West", "upi_base": 0.24, "upi_growth": 0.34, "risk_factor": 1.00},
    {"state_name": "Maharashtra", "region": "West", "upi_base": 0.34, "upi_growth": 0.32, "risk_factor": 0.88},
    {"state_name": "Gujarat", "region": "West", "upi_base": 0.30, "upi_growth": 0.30, "risk_factor": 0.85},
    {"state_name": "Madhya Pradesh", "region": "Central", "upi_base": 0.17, "upi_growth": 0.26, "risk_factor": 1.15},
    {"state_name": "Uttar Pradesh", "region": "North", "upi_base": 0.15, "upi_growth": 0.24, "risk_factor": 1.22},
    {"state_name": "Karnataka", "region": "South", "upi_base": 0.38, "upi_growth": 0.38, "risk_factor": 0.82},
]

# 24 branches (4 per state) with realistic urban/semi-urban/rural variation
BRANCHES = [
    # Rajasthan
    {"branch_id": "BR-RJ-01", "branch_name": "Jaipur Johari Bazar", "state_name": "Rajasthan", "tier": "Urban", "digital_mult": 1.22, "coll_eff_base": 0.95},
    {"branch_id": "BR-RJ-02", "branch_name": "Udaipur City", "state_name": "Rajasthan", "tier": "Semi-Urban", "digital_mult": 1.04, "coll_eff_base": 0.93},
    {"branch_id": "BR-RJ-03", "branch_name": "Jodhpur Sardarpura", "state_name": "Rajasthan", "tier": "Urban", "digital_mult": 1.12, "coll_eff_base": 0.94},
    {"branch_id": "BR-RJ-04", "branch_name": "Bikaner Rural", "state_name": "Rajasthan", "tier": "Rural", "digital_mult": 0.58, "coll_eff_base": 0.86},
    # Maharashtra
    {"branch_id": "BR-MH-01", "branch_name": "Mumbai Andheri", "state_name": "Maharashtra", "tier": "Urban", "digital_mult": 1.32, "coll_eff_base": 0.96},
    {"branch_id": "BR-MH-02", "branch_name": "Pune Shivajinagar", "state_name": "Maharashtra", "tier": "Urban", "digital_mult": 1.28, "coll_eff_base": 0.96},
    {"branch_id": "BR-MH-03", "branch_name": "Nashik Panchavati", "state_name": "Maharashtra", "tier": "Semi-Urban", "digital_mult": 0.96, "coll_eff_base": 0.92},
    {"branch_id": "BR-MH-04", "branch_name": "Nagpur Sitabuldi", "state_name": "Maharashtra", "tier": "Semi-Urban", "digital_mult": 0.90, "coll_eff_base": 0.91},
    # Gujarat
    {"branch_id": "BR-GJ-01", "branch_name": "Ahmedabad Navrangpura", "state_name": "Gujarat", "tier": "Urban", "digital_mult": 1.25, "coll_eff_base": 0.96},
    {"branch_id": "BR-GJ-02", "branch_name": "Surat Ring Road", "state_name": "Gujarat", "tier": "Urban", "digital_mult": 1.18, "coll_eff_base": 0.95},
    {"branch_id": "BR-GJ-03", "branch_name": "Rajkot Kalawad", "state_name": "Gujarat", "tier": "Semi-Urban", "digital_mult": 0.95, "coll_eff_base": 0.92},
    {"branch_id": "BR-GJ-04", "branch_name": "Vadodara Alkapuri", "state_name": "Gujarat", "tier": "Urban", "digital_mult": 1.10, "coll_eff_base": 0.94},
    # Madhya Pradesh
    {"branch_id": "BR-MP-01", "branch_name": "Indore Vijay Nagar", "state_name": "Madhya Pradesh", "tier": "Urban", "digital_mult": 1.15, "coll_eff_base": 0.93},
    {"branch_id": "BR-MP-02", "branch_name": "Bhopal MP Nagar", "state_name": "Madhya Pradesh", "tier": "Urban", "digital_mult": 1.05, "coll_eff_base": 0.92},
    {"branch_id": "BR-MP-03", "branch_name": "Jabalpur Wright Town", "state_name": "Madhya Pradesh", "tier": "Rural", "digital_mult": 0.55, "coll_eff_base": 0.85},
    {"branch_id": "BR-MP-04", "branch_name": "Gwalior Lashkar", "state_name": "Madhya Pradesh", "tier": "Semi-Urban", "digital_mult": 0.72, "coll_eff_base": 0.88},
    # Uttar Pradesh
    {"branch_id": "BR-UP-01", "branch_name": "Lucknow Gomti Nagar", "state_name": "Uttar Pradesh", "tier": "Urban", "digital_mult": 1.10, "coll_eff_base": 0.92},
    {"branch_id": "BR-UP-02", "branch_name": "Varanasi Sigra", "state_name": "Uttar Pradesh", "tier": "Rural", "digital_mult": 0.50, "coll_eff_base": 0.84},
    {"branch_id": "BR-UP-03", "branch_name": "Agra Sanjay Place", "state_name": "Uttar Pradesh", "tier": "Rural", "digital_mult": 0.56, "coll_eff_base": 0.85},
    {"branch_id": "BR-UP-04", "branch_name": "Kanpur Civil Lines", "state_name": "Uttar Pradesh", "tier": "Semi-Urban", "digital_mult": 0.82, "coll_eff_base": 0.89},
    # Karnataka
    {"branch_id": "BR-KA-01", "branch_name": "Bengaluru Indiranagar", "state_name": "Karnataka", "tier": "Urban", "digital_mult": 1.38, "coll_eff_base": 0.97},
    {"branch_id": "BR-KA-02", "branch_name": "Mysuru Saraswathipuram", "state_name": "Karnataka", "tier": "Semi-Urban", "digital_mult": 1.12, "coll_eff_base": 0.94},
    {"branch_id": "BR-KA-03", "branch_name": "Hubballi Vidyanagar", "state_name": "Karnataka", "tier": "Semi-Urban", "digital_mult": 0.98, "coll_eff_base": 0.92},
    {"branch_id": "BR-KA-04", "branch_name": "Mangaluru Hampankatta", "state_name": "Karnataka", "tier": "Urban", "digital_mult": 1.20, "coll_eff_base": 0.95},
]

LOAN_PRODUCTS = [
    {
        "product_name": "Micro Enterprise Loan",
        "product_category": "MSME",
        "interest_rate": 18.5,
        "min_amt": 50000,
        "max_amt": 350000,
        "tenures": [12, 18, 24],
        "weight": 0.28,
        "default_rate": 0.048,
        "digital_bias": 1.25,
    },
    {
        "product_name": "JLG Microfinance",
        "product_category": "Microfinance",
        "interest_rate": 22.0,
        "min_amt": 20000,
        "max_amt": 80000,
        "tenures": [12, 18],
        "weight": 0.27,
        "default_rate": 0.072,
        "digital_bias": 0.65,
    },
    {
        "product_name": "Agri & Allied Loan",
        "product_category": "Agriculture",
        "interest_rate": 14.5,
        "min_amt": 35000,
        "max_amt": 250000,
        "tenures": [12, 24],
        "weight": 0.20,
        "default_rate": 0.062,
        "digital_bias": 0.72,
    },
    {
        "product_name": "Two-Wheeler & Small Mobility",
        "product_category": "Mobility",
        "interest_rate": 16.5,
        "min_amt": 45000,
        "max_amt": 150000,
        "tenures": [18, 24, 36],
        "weight": 0.15,
        "default_rate": 0.038,
        "digital_bias": 1.38,
    },
    {
        "product_name": "Affordable Housing Improvement",
        "product_category": "Housing",
        "interest_rate": 13.5,
        "min_amt": 100000,
        "max_amt": 500000,
        "tenures": [24, 36],
        "weight": 0.10,
        "default_rate": 0.025,
        "digital_bias": 1.45,
    },
]

BORROWER_SEGMENTS = [
    "Small Trader & Kirana",
    "Women Self-Help Group",
    "Small & Marginal Farmer",
    "Salaried & Gig Worker",
]
