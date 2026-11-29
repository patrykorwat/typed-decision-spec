# Procedure: quarterly depot inventory

1. While the depot record is state-idling, the next step is scan_inventory.
2. Once the shelves are scanned (state-scanned), the next step is draft_report.
3. Once the report is drafted (state-drafted), the next step is publish_summary.

The procedure defines next steps only; it says nothing about HTTP responses or program exit codes.
