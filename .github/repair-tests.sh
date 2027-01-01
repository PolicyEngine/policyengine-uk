#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pension_report_year.py policyengine_uk/tests/test_child_benefit_entered_payer.py policyengine_uk/tests/test_council_tax_uprating.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_pension_annual_allowance_taper.py policyengine_uk/tests/test_pension_credit_housing_deductions.py policyengine_uk/tests/test_pension_credit_war_pension_properties.py policyengine_uk/tests/test_pensioner_personal_allowance.py policyengine_uk/tests/test_scottish_benefit_uprating.py policyengine_uk/tests/test_state_pension_no_split.py policyengine_uk/tests/test_student_loan_balance_uprating.py policyengine_uk/tests/test_uc_qualifying_young_person_neutralised_benefits.py policyengine_uk/tests/test_year_specific_inputs_uprating.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
