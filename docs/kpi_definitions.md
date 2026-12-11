# FinSight Financial KPI Definitions

1. **Portfolio at Risk 30 (`PAR30`)**
   - **Formula:** `SUM(outstanding_principal WHERE days_past_due > 30) / SUM(outstanding_principal) × 100`
   - **Unit:** Percentage (`%`)
   - **Interpretation:** Share of total outstanding principal exposed to accounts more than 30 days overdue.

2. **Portfolio at Risk 90 (`PAR90`)**
   - **Formula:** `SUM(outstanding_principal WHERE days_past_due > 90) / SUM(outstanding_principal) × 100`
   - **Unit:** Percentage (`%`)
   - **Interpretation:** Severe delinquency / NPA-grade principal exposure; invariant `PAR30 >= PAR90`.

3. **Collection Efficiency**
   - **Formula:** `SUM(collections_in_month) / SUM(scheduled_due_in_month) × 100`
   - **Treatment:** Prepayments are included in actual collections; partial payments are credited at face value; overdue arrears are tracked separately in `overdue_amount` while `scheduled_due_in_month` reflects contractual monthly EMI due for active schedules (`1 <= MOB <= tenure_months`).

4. **Repayment Vintage Rate**
   - **Formula:** `SUM(cumulative repayments received by cohort at MOB) / SUM(cumulative scheduled EMI due for cohort by MOB) × 100`
   - **Grain:** `(cohort_month, months_on_book)`

5. **Digital Collection Share (Value & Count)**
   - **Digital Channels:** `UPI`, `Bank Transfer`, `Debit Card` (`Cash` excluded).
   - **Value Share:** `SUM(digital payment_amount) / SUM(total payment_amount) × 100`
   - **Count Share:** `COUNT(digital txns) / COUNT(total txns) × 100`
