#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_state_pension_deferral.py policyengine_uk/tests/test_claimant_or_partner_awards_entered_directly.py policyengine_uk/tests/test_domestic_rates_uprating.py policyengine_uk/tests/test_housing_benefit_pension_age_properties.py policyengine_uk/tests/test_pension_credit_blind_child.py policyengine_uk/tests/test_pension_credit_late_inputs.py policyengine_uk/tests/test_pension_credit_young_person_income_support.py policyengine_uk/tests/test_qualifying_young_person_income_support_properties.py policyengine_uk/tests/test_september_cpi_uprating.py policyengine_uk/tests/test_state_pension_reported_weeks.py policyengine_uk/tests/test_supplied_input_tightening.py policyengine_uk/tests/test_uprating_inputs_reach_data.py policyengine_uk/tests/test_recalculation_counts.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
