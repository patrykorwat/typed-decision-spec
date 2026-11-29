# Procedure: grant reconciliation

1. While the ledger is state-empty, the next step is fetch_records.
2. After records arrive (state-fetched), the next step is reconcile_totals.
3. After totals reconcile (state-reconciled), the next step is file_report.
