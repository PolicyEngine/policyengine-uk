#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_high_value_council_tax_surcharge_deferral.py policyengine_uk/tests/test_pension_age_severe_disability_premium_properties.py policyengine_uk/tests/test_pension_credit_housing_costs_by_clause.py policyengine_uk/tests/test_pension_credit_war_pension_properties.py policyengine_uk/tests/test_personal_pension_relief_shortfall.py policyengine_uk/tests/test_september_cpi_uprating.py policyengine_uk/tests/test_state_pension_split_periods.py policyengine_uk/tests/test_war_disablement_pension_basic_rates.py policyengine_uk/tests/test_council_tax_reduction_pensioner_earnings_disregard_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
