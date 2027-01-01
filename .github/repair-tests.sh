#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_lha_scheme_split_properties.py policyengine_uk/tests/test_carer_overlapping_benefits_properties.py policyengine_uk/tests/test_carers_allowance_class_1_precision.py policyengine_uk/tests/test_carers_allowance_mixed_earnings_precision.py policyengine_uk/tests/test_childcare_birthday_receiving.py policyengine_uk/tests/test_council_tax_reduction_carer_income_properties.py policyengine_uk/tests/test_disable_simulated_benefits_carers.py policyengine_uk/tests/test_entered_directly_lifecycle.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_legacy_carer_premium_properties.py policyengine_uk/tests/test_recalculation_counts.py policyengine_uk/tests/test_split_depth.py policyengine_uk/tests/test_state_pension_split_properties.py policyengine_uk/tests/test_stored_birthday_projection.py policyengine_uk/tests/test_vehicle_tax_entered_none.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
