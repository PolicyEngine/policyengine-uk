#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_award_boundaries.py policyengine_uk/tests/test_carried_interest_trading_income.py policyengine_uk/tests/test_council_tax_reduction_claimant_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_benefit_lists.py policyengine_uk/tests/test_crossed_national_insurance_thresholds.py policyengine_uk/tests/test_english_council_tax_joint_liability.py policyengine_uk/tests/test_income_concepts_properties.py policyengine_uk/tests/test_means_test_income_properties.py policyengine_uk/tests/test_part_2_capital_income_properties.py policyengine_uk/tests/test_property_wealth_components.py policyengine_uk/tests/test_state_pension_credit_qualifying_age.py policyengine_uk/tests/test_uc_september_findings.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
