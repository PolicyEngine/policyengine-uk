#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_non_dependant_cycle_contracts.py policyengine_uk/tests/test_non_dependant_deduction_properties.py policyengine_uk/tests/test_non_dependant_spousal_maintenance.py policyengine_uk/tests/test_oxford_council_tax_reduction_band_limits.py policyengine_uk/tests/test_oxford_council_tax_reduction_universal_credit_properties.py policyengine_uk/tests/test_part_2_capital_income_disregard_inputs.py policyengine_uk/tests/test_pension_age_severe_disability_premium_properties.py policyengine_uk/tests/test_pension_contribution_deduction_rate_properties.py policyengine_uk/tests/test_pension_credit_reported_capital_properties.py policyengine_uk/tests/test_pension_credit_unclaimed_state_pension.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
