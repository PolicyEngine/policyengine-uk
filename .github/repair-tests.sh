#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_overlap_weeks.py policyengine_uk/tests/test_carer_part_year.py policyengine_uk/tests/test_carers_allowance_mixed_earnings_precision.py policyengine_uk/tests/test_lbtt_additional_dwelling_supplement_start.py policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_scottish_top_rate.py policyengine_uk/tests/test_young_carer_grant_dates.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
