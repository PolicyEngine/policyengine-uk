#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_mixed_periods.py policyengine_uk/tests/test_council_tax_reduction_uc_deductions_properties.py policyengine_uk/tests/test_uc_childcare_dates.py policyengine_uk/tests/test_uc_earnings_deductions_properties.py policyengine_uk/tests/test_uc_income_from_capital_properties.py policyengine_uk/tests/test_uc_qualifying_young_person_legacy_closure.py policyengine_uk/tests/test_uc_tax_free_childcare_choice.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
