# HarvestIQ Release 1.0 — Decision Log
**Client:** Saurashtra Cotton Ginning and Pressing Pvt. Ltd. (Gondal, Rajkot)  
**Author / Single Point of Contact:** Simon Gari Nyamawi  
**Date:** 16 December 2026  

| ID | Topic | Source / Context | Decision & Rule Applied | Impacted Rows / Scope |
|---|---|---|---|---|
| DL-01 | Benchmark Market Selection | Hetal Patel Reply #1 (16 Dec) | Match on MARKET column: use **Gondal APMC** for Gondal yard / Gondal purchases, and **Rajkot APMC** for Factory gate, Rajkot APMC, Rajkot, and blank/Direct purchases. | All 3,870 purchase rows |
| DL-02 | Broker vs. Farmer Comparison | Hetal Patel Reply #2 (16 Dec) | Evaluate broker purchases identically to farmer purchases. Track the 1% broker commission separately (roker_commission_inr), excluded from net unit price comparison. | All broker-coded rows |
| DL-03 | "High" Moisture Value | Hetal Patel Reply #3 (16 Dec) | Map MOISTURE = "High" to **12.0%** numeric moisture (lag_moisture_imputed = True). | 464 rows |
| DL-04 | Blank (NaN) Moisture Value | Hetal Patel Reply #3 (Open) | Impute blank MOISTURE as standard **8.0%** (0% rule-based deduction) and set lag_moisture_missing = True so financial totals remain complete and auditable in the Data Quality Note. | 838 rows |
| DL-05 | Percentage Weight Deductions | Hetal Patel Reply #4 (16 Dec) | Interpret "1%" and "2%" in DEDUCTION_KG as direct percentages of gross weight (gross_kg * pct / 100), not excess moisture above 8%. | 649 (1%) + 614 (2%) rows |
| DL-06 | Fractional Moisture Deduction | BRD Rule 3 & Reply #5 (Open) | Apply integer floor per full percentage point above 8%: deduction_pct = max(0, floor(moisture_pct - 8)). | All purchase rows |
| DL-07 | 11-Value Grade Mapping | BRD Rule 4 & Reply #6 (Open) | **Fine** (APMC Max): Fine, A, Saaf, Good (1,457 rows). **Medium** (APMC Modal): Medium, B, Avg (1,407 rows). **Kala** (APMC Min): Kala, Stained, C, Low (1,371 rows). | All 4,235 rows |
| DL-08 | Agmarknet Variety Matching | BRD Sec 8 & Reply #7 (Open) | Match Rajkot/Gondal APMC cotton prices by mapped variety (Shankar / S-6 vs. Bt Cotton / BG-II / Hybrid), falling back to the primary Rajkot/Gondal modal variety when a specific sub-variety has no quote on that date. | All 3,870 purchase rows |
| DL-09 | Non-Trading Days (Holidays/Sundays) | Public Market Guide & Reply #8 | Carry forward the most recent prior trading day's APMC price (up to 3 calendar days), set lag_price_carried_forward = True, and report exact count in the Data Quality Note. | Weekend / holiday purchases |
| DL-10 | Transaction Type Filtering | BRD Rule 6 & Reply #9 (Open) | Include Kapas Kharidi, Purchase, and PUR (3,870 rows) in act_purchases. Route Seed Sale, Sale, and Lint Sale (365 rows) to act_sales_context (never judged against kapas APMC prices). | 3,870 purchases vs. 365 sales |
| DL-11 | 9:00 AM Sheet Moisture Basis | Hetal Patel CR Reply (22 Dec) | The daily 9:00 AM morning summary sheet uses a **12% moisture basis** (instead of 8%) and explicitly flags all rows where MOISTURE = "High". | Daily morning sheet |
| DL-12 | Moisture Deduction Visibility (MD vs. Main Dashboard) | Hetal Patel CR Reply (22 Dec) & MD Message | Interim assumption until formal client decision: the **9:00 AM sheet is MD-only** and displays the moisture-adjusted basis; the **main dashboard hides moisture deductions** so farmers/representatives do not see them. | Dashboard & 9:00 AM sheet |
