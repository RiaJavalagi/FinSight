"""Synthetic financial inclusion data generator for FinSight.

Generates deterministic raw CSV datasets in data/raw/:
  - raw_loans.csv (52,000+ loans with seeded DQ issues)
  - raw_repayments.csv (600,000+ transactions across 30 months with seeded DQ issues)
  - seeded_manifest.json (exact counts and descriptions of injected anomalies)
"""

import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from etl.config import (
    BORROWER_SEGMENTS,
    BRANCHES,
    LOAN_PRODUCTS,
    NUM_BASE_LOANS,
    RANDOM_SEED,
    RAW_DIR,
    REPORTING_END_MONTH,
    STATES,
)


def _month_starts(start_ym: str = "2024-01", end_ym: str = REPORTING_END_MONTH) -> list[pd.Timestamp]:
    return list(pd.date_range(f"{start_ym}-01", f"{end_ym}-01", freq="MS"))


def _compute_emi(principal: np.ndarray, annual_rate: np.ndarray, tenure: np.ndarray) -> np.ndarray:
    r = (annual_rate / 100.0) / 12.0
    factor = np.power(1.0 + r, tenure)
    return np.round(principal * r * factor / (factor - 1.0), 2)


def generate_synthetic_data(seed: int = RANDOM_SEED, num_loans: int = NUM_BASE_LOANS) -> dict:
    """Generate raw loan portfolio and repayment transaction CSVs with seeded issues."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)

    months = _month_starts("2024-01", REPORTING_END_MONTH)
    num_months = len(months)  # 30 months: Jan 2024 .. Jun 2026
    as_of_date = pd.Timestamp("2026-06-30")

    state_map = {s["state_name"]: s for s in STATES}
    branch_df = pd.DataFrame(BRANCHES)
    product_df = pd.DataFrame(LOAN_PRODUCTS)

    # 1. Assign disbursement months (weighted upward over 30 months for growth)
    # Exclude 2026-06 for having >=1 instalment due? Keep 2024-01 .. 2026-05 so all loans have >=1 month seasoning,
    # plus a portion in 2026-06 (0 instalments due yet as of 2026-06-30).
    month_weights = np.linspace(0.65, 1.45, num_months)
    month_weights /= month_weights.sum()
    disb_month_idx = rng.choice(num_months, size=num_loans, p=month_weights)
    disb_days = rng.integers(1, 28, size=num_loans)
    disb_dates = pd.to_datetime([
        months[m].replace(day=int(d)) for m, d in zip(disb_month_idx, disb_days)
    ])

    # 2. Assign branches (slightly skewed toward higher-volume states like RJ, MH, UP)
    branch_weights = np.array([
        1.15 if b["state_name"] in ("Rajasthan", "Maharashtra", "Uttar Pradesh") else 0.90
        for b in BRANCHES
    ])
    branch_weights /= branch_weights.sum()
    b_idx = rng.choice(len(BRANCHES), size=num_loans, p=branch_weights)

    loan_branch_id = branch_df["branch_id"].values[b_idx]
    loan_branch_name = branch_df["branch_name"].values[b_idx]
    loan_state = branch_df["state_name"].values[b_idx]
    branch_digital_mult = branch_df["digital_mult"].values[b_idx]
    branch_coll_base = branch_df["coll_eff_base"].values[b_idx]
    state_risk_factor = np.array([state_map[s]["risk_factor"] for s in loan_state])
    state_upi_base = np.array([state_map[s]["upi_base"] for s in loan_state])
    state_upi_growth = np.array([state_map[s]["upi_growth"] for s in loan_state])

    # 3. Assign loan products
    prod_weights = product_df["weight"].values
    p_idx = rng.choice(len(LOAN_PRODUCTS), size=num_loans, p=prod_weights)
    loan_product = product_df["product_name"].values[p_idx]
    loan_category = product_df["product_category"].values[p_idx]
    loan_rate = product_df["interest_rate"].values[p_idx]
    prod_default_rate = product_df["default_rate"].values[p_idx]
    prod_digital_bias = product_df["digital_bias"].values[p_idx]

    # Loan amounts & tenures per product
    loan_amount = np.zeros(num_loans, dtype=float)
    tenure_months = np.zeros(num_loans, dtype=int)
    borrower_segment = np.empty(num_loans, dtype=object)

    seg_by_prod = {
        "Micro Enterprise Loan": (["Small Trader & Kirana", "Salaried & Gig Worker"], [0.80, 0.20]),
        "JLG Microfinance": (["Women Self-Help Group", "Small Trader & Kirana"], [0.85, 0.15]),
        "Agri & Allied Loan": (["Small & Marginal Farmer", "Small Trader & Kirana"], [0.88, 0.12]),
        "Two-Wheeler & Small Mobility": (["Salaried & Gig Worker", "Small Trader & Kirana"], [0.72, 0.28]),
        "Affordable Housing Improvement": (["Small Trader & Kirana", "Salaried & Gig Worker", "Women Self-Help Group"], [0.45, 0.40, 0.15]),
    }

    for idx_p, prod in enumerate(LOAN_PRODUCTS):
        mask = p_idx == idx_p
        cnt = int(mask.sum())
        raw_amt = rng.uniform(prod["min_amt"], prod["max_amt"], size=cnt)
        loan_amount[mask] = np.round(raw_amt / 500.0) * 500.0
        tenure_months[mask] = rng.choice(prod["tenures"], size=cnt)
        segs, sprobs = seg_by_prod[prod["product_name"]]
        borrower_segment[mask] = rng.choice(segs, size=cnt, p=sprobs)

    emi_amount = _compute_emi(loan_amount, loan_rate, tenure_months)
    total_scheduled_obligation = np.round(emi_amount * tenure_months, 2)
    principal_ratio = loan_amount / total_scheduled_obligation

    # Borrower IDs (~44,000 unique borrowers for 52,000 loans)
    borrower_nums = rng.integers(1, 44_001, size=num_loans)
    borrower_ids = np.array([f"BRW-{n:06d}" for n in borrower_nums])
    loan_ids = np.array([f"LN-{2024 + d.year - 2024}-{i + 1:06d}" for i, d in enumerate(disb_dates)])

    # 4. Latent loan risk profile
    # Effective default probability modulated by product, state, and branch efficiency
    eff_default_prob = np.clip(
        prod_default_rate * state_risk_factor * (1.0 / np.clip(branch_coll_base, 0.80, 0.98)) * 0.48,
        0.006,
        0.065,
    )
    risk_draw = rng.random(num_loans)
    is_defaulter = risk_draw < eff_default_prob
    is_chronic_late = (~is_defaulter) & (risk_draw < eff_default_prob + 0.040)
    is_occasional_late = (~is_defaulter) & (~is_chronic_late) & (risk_draw < eff_default_prob + 0.16)
    # Defaulters stop paying after a random number of months (2 to 10)
    default_start_mob = rng.integers(2, 11, size=num_loans)

    # 5. Simulate monthly repayments across all 30 calendar months
    cum_paid = np.zeros(num_loans, dtype=float)
    pay_loan_idx_list = []
    pay_dates_list = []
    pay_amounts_list = []
    pay_channels_list = []
    pay_sources_list = []

    for m_idx, m_start in enumerate(months):
        m_end = m_start + pd.offsets.MonthEnd(1)
        mob = m_idx - disb_month_idx  # 0 in disbursement month, 1 in next month, ...

        # Eligible loans with an instalment due this month (mob >= 1 and mob <= tenure_months)
        # Also allow late catchup payments if still not fully paid (mob > tenure_months but unpaid > 1)
        active_mask = (mob >= 1) & (cum_paid < total_scheduled_obligation - 1.0)
        if not active_mask.any():
            continue

        inst_due_now = np.minimum(mob, tenure_months)
        scheduled_cum_now = inst_due_now * emi_amount
        shortfall_before = np.maximum(0.0, scheduled_cum_now - cum_paid)
        remaining_total = np.maximum(0.0, total_scheduled_obligation - cum_paid)

        # Base payment propensity this month
        pay_frac = np.ones(num_loans, dtype=float)

        # Defaulters stop paying once mob >= default_start_mob
        def_stopped = active_mask & is_defaulter & (mob >= default_start_mob)
        pay_frac[def_stopped] = 0.0

        # Chronic late payers miss ~35% of months and partially catch up in others
        chr_mask = active_mask & is_chronic_late
        chr_draw = rng.random(num_loans)
        pay_frac[chr_mask & (chr_draw < 0.34)] = 0.0
        pay_frac[chr_mask & (chr_draw >= 0.34) & (chr_draw < 0.52)] = 0.55
        pay_frac[chr_mask & (chr_draw >= 0.86)] = 1.50

        # Occasional late payers miss ~12% of months and catch up later
        occ_mask = active_mask & is_occasional_late
        occ_draw = rng.random(num_loans)
        pay_frac[occ_mask & (occ_draw < 0.12)] = 0.0
        pay_frac[occ_mask & (occ_draw >= 0.78)] = 1.40

        # Branch collection efficiency shock (rural / low coll branches slightly more missed EMIs)
        branch_miss_prob = np.clip((0.975 - branch_coll_base) * 0.35, 0.0, 0.06)
        branch_miss = active_mask & (rng.random(num_loans) < branch_miss_prob)
        pay_frac[branch_miss] *= 0.0

        # Seeded missing month for branch BR-MP-03 in 2025-08: zero posted repayments in CBS extract
        if m_start.strftime("%Y-%m") == "2025-08":
            mp03_mask = active_mask & (loan_branch_id == "BR-MP-03")
            pay_frac[mp03_mask] = 0.0

        # Compute actual payment amount for this month
        # Target = min(remaining_total, max(emi_amount, shortfall_before) * pay_frac)
        # Ensure clean catch-up when pay_frac > 1
        target_due = np.where(
            pay_frac > 1.0,
            np.minimum(remaining_total, np.maximum(emi_amount, shortfall_before)),
            np.minimum(remaining_total, emi_amount * pay_frac),
        )
        # Small chance (~0.6%) of full prepayment for good loans after mob >= 6
        prepay_mask = (
            active_mask
            & (~is_defaulter)
            & (~is_chronic_late)
            & (mob >= 6)
            & (mob < tenure_months - 1)
            & (rng.random(num_loans) < 0.005)
        )
        target_due[prepay_mask] = remaining_total[prepay_mask]

        # Ensure seeded missing month for branch BR-MP-03 in 2025-08 has strictly zero transactions
        if m_start.strftime("%Y-%m") == "2025-08":
            mp03_mask = active_mask & (loan_branch_id == "BR-MP-03")
            target_due[mp03_mask] = 0.0

        # Clamp strictly so cumulative paid never exceeds total scheduled obligation
        amt_paid = np.round(np.minimum(remaining_total, target_due), 2)
        paid_idx = np.where(active_mask & (amt_paid >= 1.0))[0]

        if len(paid_idx) == 0:
            continue

        cum_paid[paid_idx] = np.round(cum_paid[paid_idx] + amt_paid[paid_idx], 2)

        # Payment dates within the month (bounded by disbursement day if mob==1, else 1..28)
        p_days = np.clip(disb_days[paid_idx] + rng.integers(-2, 6, size=len(paid_idx)), 1, int(m_end.day))
        p_dates = np.array([f"{m_start.year:04d}-{m_start.month:02d}-{int(d):02d}" for d in p_days])

        # Payment channel probabilities evolving over time (0 -> 1 over 30 months)
        time_prog = m_idx / max(1, num_months - 1)
        upi_p = np.clip(
            (state_upi_base[paid_idx] + state_upi_growth[paid_idx] * time_prog)
            * branch_digital_mult[paid_idx]
            * prod_digital_bias[paid_idx],
            0.05,
            0.76,
        )
        bt_p = np.clip(0.11 * branch_digital_mult[paid_idx] * prod_digital_bias[paid_idx] + 0.03 * time_prog, 0.03, 0.22)
        dc_p = np.clip(0.05 * branch_digital_mult[paid_idx] + 0.015 * time_prog, 0.02, 0.10)
        # Ensure sum of digital <= 0.90 so cash stays >= 0.10
        dig_sum = upi_p + bt_p + dc_p
        scale = np.where(dig_sum > 0.90, 0.90 / dig_sum, 1.0)
        upi_p *= scale
        bt_p *= scale
        dc_p *= scale
        cash_p = 1.0 - (upi_p + bt_p + dc_p)

        u = rng.random(len(paid_idx))
        ch = np.where(
            u < upi_p,
            "UPI",
            np.where(
                u < upi_p + bt_p,
                "Bank Transfer",
                np.where(u < upi_p + bt_p + dc_p, "Debit Card", "Cash"),
            ),
        )

        # Source system tag: ~35% of UPI comes via UPI_GATEWAY_BATCH (which exports in PAISE!)
        src = np.where(
            (ch == "UPI") & (rng.random(len(paid_idx)) < 0.35),
            "UPI_GATEWAY_BATCH",
            np.where(ch == "Cash", "BRANCH_CASH_DESK", "CORE_CBS_BATCH"),
        )

        pay_loan_idx_list.append(paid_idx)
        pay_dates_list.append(p_dates)
        pay_amounts_list.append(amt_paid[paid_idx])
        pay_channels_list.append(ch)
        pay_sources_list.append(src)

    # Concatenate all clean repayment transactions
    all_pay_loan_idx = np.concatenate(pay_loan_idx_list)
    all_pay_dates = np.concatenate(pay_dates_list)
    all_pay_amounts = np.concatenate(pay_amounts_list)
    all_pay_channels = np.concatenate(pay_channels_list)
    all_pay_sources = np.concatenate(pay_sources_list)
    num_clean_payments = len(all_pay_loan_idx)

    # Sort repayments chronologically for clean IDs
    order = np.argsort(all_pay_dates, kind="mergesort")
    all_pay_loan_idx = all_pay_loan_idx[order]
    all_pay_dates = all_pay_dates[order]
    all_pay_amounts = all_pay_amounts[order]
    all_pay_channels = all_pay_channels[order]
    all_pay_sources = all_pay_sources[order]

    payment_ids = np.array([f"PAY-{i + 1:07d}" for i in range(num_clean_payments)])

    # 6. Compute final loan status as of 2026-06-30 consistent with cum_paid
    months_elapsed = np.asarray((as_of_date.year - disb_dates.year) * 12 + (as_of_date.month - disb_dates.month))
    instalments_due = np.asarray(np.minimum(months_elapsed, tenure_months), dtype=int)
    instalments_paid = np.asarray(np.minimum(instalments_due, np.floor((cum_paid + 0.5) / emi_amount).astype(int)), dtype=int)
    outstanding_principal = np.asarray(np.maximum(0.0, np.round(loan_amount - cum_paid * principal_ratio, 2)), dtype=float)
    # Force exact zero if fully paid
    fully_paid_mask = cum_paid >= (total_scheduled_obligation - 1.0)
    outstanding_principal[fully_paid_mask] = 0.0
    instalments_paid[fully_paid_mask] = instalments_due[fully_paid_mask]

    shortfall_final = np.maximum(0.0, instalments_due * emi_amount - cum_paid)
    unpaid_inst = np.ceil(np.maximum(0.0, shortfall_final - 1.0) / emi_amount).astype(int)

    dpd = np.zeros(num_loans, dtype=int)
    unpaid_mask = (~fully_paid_mask) & (unpaid_inst > 0)
    for i in np.where(unpaid_mask)[0]:
        earliest_unpaid_inst_num = int(instalments_due[i] - unpaid_inst[i] + 1)
        due_date = disb_dates[i] + pd.DateOffset(months=earliest_unpaid_inst_num)
        dpd[i] = max(0, int((as_of_date - due_date).days))

    loan_status = np.where(
        outstanding_principal <= 0.01,
        "Closed",
        np.where(dpd > 90, "NPA / Default", np.where(dpd > 0, "Overdue", "Active")),
    )

    loans_df = pd.DataFrame({
        "loan_id": loan_ids,
        "borrower_id": borrower_ids,
        "disbursement_date": disb_dates.strftime("%Y-%m-%d"),
        "branch_id": loan_branch_id,
        "branch_name": loan_branch_name,
        "state": loan_state,
        "product_name": loan_product,
        "product_category": loan_category,
        "interest_rate": loan_rate,
        "borrower_segment": borrower_segment,
        "loan_amount": loan_amount,
        "tenure_months": tenure_months,
        "emi_amount": emi_amount,
        "instalments_due": instalments_due,
        "instalments_paid": instalments_paid,
        "outstanding_principal": outstanding_principal,
        "days_past_due": dpd,
        "loan_status": loan_status,
        "source_system": "CORE_LMS",
        "amount_unit": "INR",
    })

    repayments_df = pd.DataFrame({
        "payment_id": payment_ids,
        "loan_id": loan_ids[all_pay_loan_idx],
        "branch_id": loan_branch_id[all_pay_loan_idx],
        "payment_date": all_pay_dates,
        "payment_amount": all_pay_amounts,
        "payment_channel": all_pay_channels,
        "source_system": all_pay_sources,
        "amount_unit": np.where(all_pay_sources == "UPI_GATEWAY_BATCH", "PAISE", "INR"),
    })

    # Convert UPI_GATEWAY_BATCH amounts to PAISE (x100) in raw extract!
    paise_mask = repayments_df["amount_unit"] == "PAISE"
    repayments_df.loc[paise_mask, "payment_amount"] = np.round(
        repayments_df.loc[paise_mask, "payment_amount"] * 100.0, 0
    )
    num_paise_rows = int(paise_mask.sum())

    # 7. Inject seeded data-quality issues cleanly and deterministically
    manifest = {
        "base_clean_loans": int(num_loans),
        "base_clean_payments": int(num_clean_payments),
        "missing_branch_month": {
            "branch_id": "BR-MP-03",
            "branch_name": "Jabalpur Wright Town",
            "month": "2025-08",
            "description": "All repayment transactions omitted for BR-MP-03 in 2025-08 due to simulated CBS batch outage.",
        },
        "paise_unit_rows": {
            "source_system": "UPI_GATEWAY_BATCH",
            "count": num_paise_rows,
            "description": "Repayment amounts exported in paise (100x INR) with amount_unit='PAISE'.",
        },
    }

    # --- Seeded Loan Issues ---
    # L1: Exact duplicate loan rows (120 rows)
    l_exact_dups = loans_df.sample(n=120, random_state=seed + 1).copy()
    # L2: Duplicate loan_id with altered outstanding_principal (35 rows)
    l_pk_dups = loans_df.sample(n=35, random_state=seed + 2).copy()
    l_pk_dups["outstanding_principal"] = np.round(l_pk_dups["outstanding_principal"] * 1.05 + 500.0, 2)
    l_pk_dups["source_system"] = "CORE_LMS_STALE"

    # Helper to build synthetic bad loan rows (quarantinable, using distinct bad IDs so clean 52,000 remain intact)
    def _bad_loans(n: int, tag: str, s_offset: int) -> pd.DataFrame:
        b = loans_df.sample(n=n, random_state=seed + s_offset).copy().reset_index(drop=True)
        b["loan_id"] = [f"LN-ERR-{tag}-{i+1:03d}" for i in range(n)]
        return b

    # L3: Negative loan amounts (12 rows)
    l_neg_amt = _bad_loans(12, "NEGAMT", 3)
    l_neg_amt["loan_amount"] = -np.abs(l_neg_amt["loan_amount"])

    # L4: Negative outstanding principal (15 rows)
    l_neg_prin = _bad_loans(15, "NEGPRIN", 4)
    l_neg_prin["outstanding_principal"] = -np.round(rng.uniform(500, 15000, size=15), 2)

    # L5: Invalid disbursement dates (18 rows)
    l_bad_dates = _bad_loans(18, "BADDATE", 5)
    bad_date_vals = ["2025-02-30", "99/99/2025", "INVALID_DATE", "2099-12-31", "1900-01-01", "2024-13-45"]
    l_bad_dates["disbursement_date"] = [bad_date_vals[i % len(bad_date_vals)] for i in range(18)]

    # L6: Missing branch_id on valid loans (repairable via branch_name lookup in staging) (15 rows)
    l_null_branch_idx = loans_df.sample(n=15, random_state=seed + 6).index
    loans_df.loc[l_null_branch_idx, "branch_id"] = np.nan

    # L7: Missing borrower_segment on valid loans (repairable via product default in staging) (30 rows)
    l_null_seg_idx = loans_df.sample(n=30, random_state=seed + 7).index
    loans_df.loc[l_null_seg_idx, "borrower_segment"] = np.nan

    # L8: instalments_paid > instalments_due (8 rows)
    l_bad_inst = _bad_loans(8, "BADINST", 8)
    l_bad_inst["instalments_due"] = 6
    l_bad_inst["instalments_paid"] = 9

    # L9: Null loan_id primary keys (10 rows)
    l_null_pk = _bad_loans(10, "NULLPK", 9)
    l_null_pk["loan_id"] = np.nan

    raw_loans = pd.concat(
        [loans_df, l_exact_dups, l_pk_dups, l_neg_amt, l_neg_prin, l_bad_dates, l_bad_inst, l_null_pk],
        ignore_index=True,
    )
    raw_loans = raw_loans.sample(frac=1.0, random_state=seed + 10).reset_index(drop=True)

    # --- Seeded Repayment Issues ---
    # R1: Exact duplicate payment rows (250 rows)
    r_exact_dups = repayments_df.sample(n=250, random_state=seed + 11).copy()
    # R2: Duplicate payment_id with modified amount (40 rows)
    r_pk_dups = repayments_df.sample(n=40, random_state=seed + 12).copy()
    r_pk_dups["payment_amount"] = np.round(r_pk_dups["payment_amount"] + 250.0, 2)
    r_pk_dups["source_system"] = "CORE_CBS_RETRY"

    def _bad_payments(n: int, tag: str, s_offset: int) -> pd.DataFrame:
        p = repayments_df[repayments_df["amount_unit"] == "INR"].sample(n=n, random_state=seed + s_offset).copy().reset_index(drop=True)
        p["payment_id"] = [f"PAY-ERR-{tag}-{i+1:04d}" for i in range(n)]
        return p

    # R3: Negative and zero payment amounts (45 negative + 15 zero)
    r_neg_amt = _bad_payments(45, "NEGAMT", 13)
    r_neg_amt["payment_amount"] = -np.abs(r_neg_amt["payment_amount"])
    r_zero_amt = _bad_payments(15, "ZEROAMT", 14)
    r_zero_amt["payment_amount"] = 0.0

    # R4: Invalid payment dates (24 rows)
    r_bad_dates = _bad_payments(24, "BADDATE", 15)
    bad_pdate_vals = ["2025-02-29", "2024-13-01", "BAD_DATE", "2099-01-15", "1899-12-31", "not_a_date"]
    r_bad_dates["payment_date"] = [bad_pdate_vals[i % len(bad_pdate_vals)] for i in range(24)]

    # R5: Missing payment_channel (55 rows) and null payment_id (12 rows)
    r_null_ch = _bad_payments(55, "NULLCH", 16)
    r_null_ch["payment_channel"] = np.nan
    r_null_pk = _bad_payments(12, "NULLPK", 17)
    r_null_pk["payment_id"] = np.nan

    # R6 (Subtle/Undetected edge case): 25 micro-instalment rows on Closed loans from LEGACY_BATCH
    # stored in paise (100x) but mislabelled as amount_unit='INR' (plausible prepayment values;
    # because the loans are already Closed with outstanding_principal=0, standard DQ & REC-23 miss them)
    closed_loan_set = set(loan_ids[fully_paid_mask])
    is_closed_rep = repayments_df["loan_id"].isin(closed_loan_set)
    legacy_candidates = repayments_df[
        is_closed_rep
        & (repayments_df["amount_unit"] == "INR")
        & (repayments_df["payment_amount"] <= 2500.0)
    ]
    picked = legacy_candidates.sample(n=25, random_state=seed + 18).index
    repayments_df.loc[picked, "payment_amount"] = np.round(
        repayments_df.loc[picked, "payment_amount"] * 100.0, 2
    )
    repayments_df.loc[picked, "source_system"] = "LEGACY_BATCH"
    # Keep amount_unit = 'INR' intentionally so unit-flag rules miss these 25 rows!

    raw_repayments = pd.concat(
        [repayments_df, r_exact_dups, r_pk_dups, r_neg_amt, r_zero_amt, r_bad_dates, r_null_ch, r_null_pk],
        ignore_index=True,
    )
    raw_repayments = raw_repayments.sample(frac=1.0, random_state=seed + 19).reset_index(drop=True)

    raw_loans_path = RAW_DIR / "raw_loans.csv"
    raw_repayments_path = RAW_DIR / "raw_repayments.csv"
    raw_loans.to_csv(raw_loans_path, index=False)
    raw_repayments.to_csv(raw_repayments_path, index=False)

    manifest["loans_injected"] = {
        "exact_duplicate_rows": 120,
        "duplicate_loan_ids": 35,
        "negative_loan_amount": 12,
        "negative_outstanding_principal": 15,
        "invalid_disbursement_date": 18,
        "null_branch_id_repairable": 15,
        "null_borrower_segment_repairable": 30,
        "instalments_paid_gt_due": 8,
        "null_loan_id": 10,
        "total_raw_loan_rows": int(len(raw_loans)),
    }
    manifest["repayments_injected"] = {
        "exact_duplicate_rows": 250,
        "duplicate_payment_ids": 40,
        "negative_payment_amount": 45,
        "zero_payment_amount": 15,
        "invalid_payment_date": 24,
        "null_payment_channel": 55,
        "null_payment_id": 12,
        "paise_explicitly_flagged": num_paise_rows,
        "paise_mislabelled_as_inr_subtle": 25,
        "total_raw_payment_rows": int(len(raw_repayments)),
    }

    manifest_path = RAW_DIR / "seeded_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return manifest


if __name__ == "__main__":
    summary = generate_synthetic_data()
    print("Synthetic raw data generated successfully:")
    print(json.dumps(summary, indent=2))
