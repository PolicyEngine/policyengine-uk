#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_pension_credit_blind_child.py policyengine_uk/tests/test_pension_growth_after_2034.py policyengine_uk/tests/test_state_pension_reported_weeks.py policyengine_uk/tests/test_pension_credit_exceptions.py policyengine_uk/tests/test_housing_benefit_pension_age_cohorts.py policyengine_uk/tests/test_pension_credit_late_inputs.py policyengine_uk/tests/test_savings_credit_eligibility.py policyengine_uk/tests/test_uc_non_dep_pension_credit.py policyengine_uk/tests/test_council_tax_reduction_pensioner_children_tariff_properties.py policyengine_uk/tests/test_pension_credit_carer_income_properties.py policyengine_uk/tests/test_pension_tax_allowance_properties.py policyengine_uk/tests/test_state_pension_split_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
