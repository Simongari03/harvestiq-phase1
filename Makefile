.PHONY: ingest validate dashboard test

ingest:
python pipeline/ingest.py

validate:
python pipeline/validate.py

dashboard:
streamlit run dashboard/app.py

test:
pytest -v
