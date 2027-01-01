#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_pensioner_unlisted_carers.py policyengine_uk/tests/test_pension_credit_housing_costs.py policyengine_uk/tests/test_pensioner_payment_qualifying_week.py policyengine_uk/tests/test_state_pension_subset.py policyengine_uk/tests/test_benefit_cap_and_ctr_pension_age_properties.py policyengine_uk/tests/test_pension_age_projection_invariants.py policyengine_uk/tests/test_pension_credit_unclaimed_state_pension.py policyengine_uk/tests/test_state_pension_credit_qualifying_age.py policyengine_uk/tests/test_war_widows_pension.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_pension_credit_housing_deductions.py policyengine_uk/tests/test_recalculation_counts.py policyengine_uk/tests/test_tax_credits_pension_credit_passport_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
