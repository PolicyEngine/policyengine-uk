#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pension_observations.py policyengine_uk/tests/test_category_d_state_pension.py policyengine_uk/tests/test_council_tax_reduction_pensioner_unlisted_carers.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_pension_annual_allowance_properties.py policyengine_uk/tests/test_pension_credit_housing_costs_by_clause.py policyengine_uk/tests/test_pension_credit_uprating.py policyengine_uk/tests/test_pensioner_payment_qualifying_week.py policyengine_uk/tests/test_savings_income_uprating.py policyengine_uk/tests/test_state_pension_legal_split.py policyengine_uk/tests/test_statutory_pension_edges.py policyengine_uk/tests/test_uc_qualifying_young_person_legacy_closure.py policyengine_uk/tests/test_winter_heating_qualifying_week.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
