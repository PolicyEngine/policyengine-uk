#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_lha_scheme_split_properties.py policyengine_uk/tests/test_child_and_adult_definitions_properties.py policyengine_uk/tests/test_cost_of_living_payment_properties.py policyengine_uk/tests/test_housing_benefit_earnings_disregard_properties.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_ni_disability_mitigation.py policyengine_uk/tests/test_oxford_council_tax_reduction_universal_credit_properties.py policyengine_uk/tests/test_reported_legacy_award_screening.py policyengine_uk/tests/test_tax_credits_state_pension_step_one_properties.py policyengine_uk/tests/test_uc_receiving_education_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
