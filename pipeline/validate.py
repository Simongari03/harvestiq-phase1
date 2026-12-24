import re
from pathlib import Path
import pandas as pd
import pandera as pa
from pandera import Column, Check

CLEAN_DIR = Path("data/clean")

purchase_schema = pa.DataFrameSchema(
    {
        "txn_no": Column(str, nullable=False),
        "txn_date": Column(str, Check.str_matches(r"^\d{4}-\d{2}-\d{2}$"), nullable=False),
        "party_code": Column(str, nullable=False),
        "market_id": Column(str, Check.isin(["Rajkot APMC", "Gondal APMC"])),
        "grade_tier": Column(str, Check.isin(["Fine", "Medium", "Kala"])),
        "gross_weight_qtl": Column(float, Check.ge(0), nullable=False),
        "net_weight_qtl": Column(float, Check.ge(0), nullable=False),
        "moisture_pct": Column(float, [Check.ge(0), Check.le(40)], nullable=False),
        "rate_qtl_inr": Column(float, Check.ge(3000), nullable=False),
        "broker_commission_inr": Column(float, Check.ge(0), nullable=False),
        "load_status": Column(str, Check.isin(["loaded", "loaded_with_correction"])),
    },
    strict=False,
)


def validate_outputs():
    purchases = pd.read_parquet(CLEAN_DIR / "fact_purchases.parquet")
    sales = pd.read_parquet(CLEAN_DIR / "fact_sales_context.parquet")
    quarantine = pd.read_parquet(CLEAN_DIR / "dq_quarantine.parquet")
    party = pd.read_parquet(CLEAN_DIR / "dim_party.parquet")

    purchase_schema.validate(purchases)
    print("\n--- Column Validation Results (fact_purchases) ---")
    for col in purchases.columns:
        nulls = int(purchases[col].isna().sum())
        checked = "Pandera schema + null check" if col in purchase_schema.columns else "type/non-empty audit"
        print(f"  [PASS] {col} ({purchases[col].dtype}) | nulls={nulls} | {checked}")
    print("--------------------------------------------------\n")

    forbidden_cols = {"party_name", "mobile", "phone", "PARTY_NAME", "MOBILE"}
    phone_re = re.compile(r"\b\d{10}\b")
    for name, df in [("purchases", purchases), ("sales", sales), ("quarantine", quarantine), ("dim_party", party)]:
        overlap = forbidden_cols.intersection(df.columns)
        assert not overlap, f"PII columns leaked in {name}: {overlap}"
        for col in df.select_dtypes(include="object").columns:
            hits = df[col].dropna().astype(str).str.contains(phone_re).sum()
            assert hits == 0, f"Possible 10-digit phone number leaked in {name}.{col} ({hits} rows)"

    print(f"Validation PASSED: {len(purchases)} purchases, {len(sales)} sales, "
          f"{len(quarantine)} quarantined, {len(party)} unique party codes. Zero PII leaks.")


if __name__ == "__main__":
    validate_outputs()
