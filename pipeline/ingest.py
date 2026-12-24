import re
import hashlib
import math
from pathlib import Path
import pandas as pd

RAW_DIR = Path("data/raw")
CLEAN_DIR = Path("data/clean")
REPORTS_DIR = Path("reports")

GRADE_MAP = {
    "fine": "Fine", "a": "Fine", "saaf": "Fine", "good": "Fine",
    "medium": "Medium", "b": "Medium", "avg": "Medium",
    "kala": "Kala", "stained": "Kala", "c": "Kala", "low": "Kala",
}

PURCHASE_TYPES = {"kapas kharidi", "purchase", "pur"}
SALES_TYPES = {"seed sale", "sale", "lint sale"}


def map_market(val) -> str:
    if pd.isna(val) or str(val).strip() == "":
        return "Rajkot APMC"
    s = str(val).strip().lower()
    if "gondal" in s:
        return "Gondal APMC"
    return "Rajkot APMC"


def parse_moisture(val):
    if pd.isna(val) or str(val).strip() == "":
        return 8.0, False, True, "blank_moisture_imputed_8pct"
    s = str(val).strip()
    if s.lower() == "high":
        return 12.0, True, False, "high_moisture_imputed_12pct"
    s_clean = s.replace("%", "").strip()
    try:
        return float(s_clean), False, False, ""
    except ValueError:
        return 8.0, False, True, "unparseable_moisture_imputed_8pct"


def parse_deduction_kg(val, gross_kg: float):
    if pd.isna(val) or str(val).strip() == "":
        return 0.0, False, ""
    s = str(val).strip()
    if s.endswith("%"):
        try:
            pct = float(s[:-1].strip())
            return round(gross_kg * pct / 100.0, 4), True, f"pct_deduction_{s}"
        except ValueError:
            return 0.0, False, "unparseable_deduction"
    try:
        return float(s), False, ""
    except ValueError:
        return 0.0, False, "unparseable_deduction"


def to_quintals(qty: float, unit: str) -> tuple[float, bool]:
    u = str(unit).strip().lower() if pd.notna(unit) else "qtl"
    if "man" in u:
        return qty * 0.20, True
    if "kg" in u:
        return qty * 0.01, True
    return qty, False


def normalize_rate_qtl(rate: float) -> tuple[float, bool]:
    if rate < 3000:
        return rate * 5.0, True
    return rate, False


def strip_pii_text(text: str) -> str:
    return re.sub(r"\b\d{10}\b", "[REDACTED]", str(text))




def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as fp:
        for chunk in iter(lambda: fp.read(8192), b''):
            h.update(chunk)
    return h.hexdigest()


def load_and_clean():
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    csv_files = sorted(RAW_DIR.glob("SCGP_kapas_*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No SCGP_kapas_*.csv files found in {RAW_DIR.resolve()}")

    file_stats = []
    frames = []

    checksums_before = {f.name: sha256_file(f) for f in csv_files}
    for f in csv_files:
        df = pd.read_csv(f, dtype=str)
        df.columns = [c.strip().upper() for c in df.columns]
        df["SOURCE_FILE"] = f.name
        file_stats.append((f.name, len(df)))
        frames.append(df)

    raw = pd.concat(frames, ignore_index=True)

    dup_mask = raw.duplicated(subset=[c for c in raw.columns if c != "SOURCE_FILE"], keep="first")
    test_mask = raw.get("TXN_NO", pd.Series("", index=raw.index)).astype(str).str.lower().str.contains("test|demo|sample", na=False)

    records = []
    for idx, row in raw.iterrows():
        txn_no = str(row.get("TXN_NO", "")).strip()
        txn_type_raw = str(row.get("TXN_TYPE", "")).strip()
        txn_type_low = txn_type_raw.lower()

        reasons = []
        status = "loaded"

        if dup_mask.iloc[idx]:
            status = "quarantined"
            reasons.append("exact_duplicate")
        elif test_mask.iloc[idx]:
            status = "quarantined"
            reasons.append("test_row")

        txn_date = pd.to_datetime(row.get("TXN_DATE"), errors="coerce", dayfirst=True)
        pay_date = pd.to_datetime(row.get("PAY_DATE"), errors="coerce", dayfirst=True)
        if status != "quarantined" and pd.isna(txn_date):
            status = "quarantined"
            reasons.append("invalid_txn_date")

        try:
            qty_raw = float(str(row.get("QTY", "0")).replace(",", "").strip())
        except ValueError:
            qty_raw = float("nan")

        unit_raw = str(row.get("UNIT", "Qtl")).strip()
        gross_qtl, unit_converted = to_quintals(qty_raw, unit_raw) if pd.notna(qty_raw) else (float("nan"), False)
        gross_kg = gross_qtl * 100.0 if pd.notna(gross_qtl) else 0.0
        if unit_converted:
            reasons.append(f"unit_converted_from_{unit_raw.lower()}")

        try:
            rate_raw = float(str(row.get("RATE", "0")).replace(",", "").strip())
        except ValueError:
            rate_raw = float("nan")

        rate_qtl, rate_converted = normalize_rate_qtl(rate_raw) if pd.notna(rate_raw) else (float("nan"), False)
        if rate_converted:
            reasons.append("rate_converted_man_to_qtl")

        moisture_pct, flag_m_imp, flag_m_miss, m_reason = parse_moisture(row.get("MOISTURE"))
        if m_reason:
            reasons.append(m_reason)

        ded_kg, flag_ded_pct, d_reason = parse_deduction_kg(row.get("DEDUCTION_KG"), gross_kg)
        if d_reason:
            reasons.append(d_reason)

        expected_ded_pct = max(0, math.floor(moisture_pct - 8.0))
        expected_ded_kg = round(gross_kg * expected_ded_pct / 100.0, 4)
        net_qtl = round(max(0.0, gross_kg - ded_kg) / 100.0, 6)

        total_amount = round(gross_qtl * rate_qtl, 2) if (pd.notna(gross_qtl) and pd.notna(rate_qtl)) else 0.0
        party_type = str(row.get("PARTY_TYPE", "Farmer")).strip().title()
        broker_comm = round(0.01 * total_amount, 2) if "broker" in party_type.lower() else 0.0

        grade_raw = str(row.get("GRADE", "")).strip()
        grade_tier = GRADE_MAP.get(grade_raw.lower(), "Medium")

        if status == "loaded" and reasons:
            status = "loaded_with_correction"

        records.append({
            "txn_no": txn_no,
            "source_file": row["SOURCE_FILE"],
            "txn_date": txn_date.strftime("%Y-%m-%d") if pd.notna(txn_date) else None,
            "pay_date": pay_date.strftime("%Y-%m-%d") if pd.notna(pay_date) else None,
            "payment_delay_days": int((pay_date - txn_date).days) if (pd.notna(txn_date) and pd.notna(pay_date)) else None,
            "txn_type_raw": txn_type_raw,
            "is_purchase": txn_type_low in PURCHASE_TYPES,
            "is_sale": txn_type_low in SALES_TYPES,
            "party_code": str(row.get("PARTY_CODE", "")).strip() or "UNKNOWN",
            "party_type": party_type,
            "village": str(row.get("VILLAGE", "")).strip(),
            "market_id": map_market(row.get("MARKET")),
            "grade_raw": grade_raw,
            "grade_tier": grade_tier,
            "gross_weight_qtl": round(gross_qtl, 6) if pd.notna(gross_qtl) else None,
            "actual_deduction_kg": round(ded_kg, 4),
            "expected_deduction_kg": expected_ded_kg,
            "net_weight_qtl": net_qtl,
            "moisture_pct": moisture_pct,
            "flag_moisture_imputed": flag_m_imp,
            "flag_moisture_missing": flag_m_miss,
            "flag_deduction_pct": flag_ded_pct,
            "rate_qtl_inr": round(rate_qtl, 2) if pd.notna(rate_qtl) else None,
            "total_amount_inr": total_amount,
            "broker_commission_inr": broker_comm,
            "load_status": status,
            "status_reason": strip_pii_text("; ".join(reasons)) if reasons else "clean",
        })

    clean = pd.DataFrame(records)

    purchases = clean[(clean["load_status"] != "quarantined") & (clean["is_purchase"])].copy()
    sales = clean[(clean["load_status"] != "quarantined") & (clean["is_sale"])].copy()
    quarantine = clean[clean["load_status"] == "quarantined"].copy()

    dim_party = (
        clean[["party_code", "party_type", "village"]]
        .drop_duplicates(subset=["party_code"])
        .sort_values("party_code")
    )
    dim_market = pd.DataFrame([
        {"market_id": "Rajkot APMC", "benchmark_rule": "Factory gate, Rajkot, blank/Direct"},
        {"market_id": "Gondal APMC", "benchmark_rule": "Gondal yard, Gondal"},
    ])

    purchases.to_parquet(CLEAN_DIR / "fact_purchases.parquet", index=False)
    sales.to_parquet(CLEAN_DIR / "fact_sales_context.parquet", index=False)
    quarantine.to_parquet(CLEAN_DIR / "dq_quarantine.parquet", index=False)
    dim_party.to_parquet(CLEAN_DIR / "dim_party.parquet", index=False)
    dim_market.to_parquet(CLEAN_DIR / "dim_market.parquet", index=False)

    total_raw = sum(n for _, n in file_stats)
    status_counts = clean["load_status"].value_counts().to_dict()
    lines = [
        "# Load & Reconciliation Report",
        f"- **Files loaded:** {len(file_stats)}",
        f"- **Total raw rows:** {total_raw}",
        f"- **act_purchases:** {len(purchases)}",
        f"- **act_sales_context:** {len(sales)}",
        f"- **dq_quarantine:** {len(quarantine)}",
        f"- **Reconciled total:** {len(purchases) + len(sales) + len(quarantine)}",
        "",
        "## Load Status Breakdown",
        f"- loaded: {status_counts.get('loaded', 0)}",
        f"- loaded_with_correction: {status_counts.get('loaded_with_correction', 0)}",
        f"- quarantined: {status_counts.get('quarantined', 0)}",
        "",
        "## Row Counts by Source File",
        "| File | Raw Rows |",
        "|---|---|",
    ]
    for fname, cnt in file_stats:
        lines.append(f"| {fname} | {cnt} |")

    checksums_after = {f.name: sha256_file(f) for f in csv_files}
    checksum_ok = all(checksums_before[k] == checksums_after[k] for k in checksums_before)
    assert checksum_ok, "Raw file checksum mismatch detected!"

    dups_tests = quarantine[quarantine["status_reason"].str.contains("duplicate|test_row", na=False)]
    dups_tests[["txn_no", "source_file", "txn_date", "status_reason"]].to_csv(
        REPORTS_DIR / "duplicates_and_test_rows.csv", index=False
    )

    lines.extend([
        "",
        "## Raw File Integrity (SHA-256 Checksums)",
        f"- **All raw files unchanged on disk:** `{'PASS' if checksum_ok else 'FAIL'}`",
        "| File | SHA-256 (first 16 chars) | Match |",
        "|---|---|---|",
    ])
    for fname, _ in file_stats:
        h = checksums_before[fname][:16]
        m = "PASS" if checksums_before[fname] == checksums_after[fname] else "FAIL"
        lines.append(f"| `{fname}` | `{h}...` | {m} |")

    (REPORTS_DIR / "reconciliation.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Loaded {len(file_stats)} files ({total_raw} raw rows) -> "
          f"{len(purchases)} purchases, {len(sales)} sales, {len(quarantine)} quarantined.")


if __name__ == "__main__":
    load_and_clean()
