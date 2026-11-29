# Procedure: the ten-Days rule on presented bills (Article I, Section 7, clause 2)

Source: https://www.archives.gov/founding-docs/constitution-transcript
Retrieved: 2026-11-29
License: Public domain (U.S. Government work)

Verbatim excerpt:
"If any Bill shall not be returned by the President within ten Days (Sundays excepted) after it shall have been presented to him, the Same shall be a Law, in like Manner as if he had signed it, unless the Congress by their Adjournment prevent its Return, in which Case it shall not be a Law."

Derived next-step table:
1. While a presented bill sits with the President (state-bill-presented), the next step is await_return_within_ten_days (ten Days, Sundays excepted).
2. Once ten Days have elapsed without a return (state-ten-days-elapsed-no-return), the next step is record_law_as_if_signed (the Same shall be a Law, in like Manner as if he had signed it).
3. If the Congress by their Adjournment prevents the return within those ten Days (state-return-prevented-by-adjournment), the next step is record_not_a_law.

The procedure defines next steps only; it says nothing about HTTP responses or program exit codes.
