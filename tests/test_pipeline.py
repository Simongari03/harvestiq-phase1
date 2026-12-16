import math

def calc_moisture_deduction_pct(moisture: float) -> int:
    if moisture <= 8.0:
        return 0
    return math.floor(moisture - 8.0)

def test_stack_imports():
    import duckdb, polars, pandas, pandera, streamlit
    assert duckdb is not None

def test_moisture_deduction_rule():
    assert calc_moisture_deduction_pct(8.0) == 0
    assert calc_moisture_deduction_pct(9.5) == 1
    assert calc_moisture_deduction_pct(12.0) == 4
