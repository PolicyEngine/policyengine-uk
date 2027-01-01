#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_benefits_war_widows_pension.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_unstated_benefit.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_pension_annual_allowance_taper.py policyengine_uk/tests/test_pension_credit_income_losses.py policyengine_uk/tests/test_pension_credit_young_person_income_support.py policyengine_uk/tests/test_qualifying_young_person_terminal_date_properties.py policyengine_uk/tests/test_state_pension_split_properties.py policyengine_uk/tests/test_war_widows_pension.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
