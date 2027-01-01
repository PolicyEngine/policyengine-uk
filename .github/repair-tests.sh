#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_hb_decision_and_spare_bedroom.py policyengine_uk/tests/test_benefit_cap_reduction_applied_properties.py policyengine_uk/tests/test_council_tax_reduction_devolved_working_age_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_unlisted_carers.py policyengine_uk/tests/test_disable_simulated_benefits_esa_holder.py policyengine_uk/tests/test_esa_permitted_work_nlw_reforms.py policyengine_uk/tests/test_housing_benefit_credited_couples.py policyengine_uk/tests/test_housing_benefit_meal_weeks.py policyengine_uk/tests/test_housing_benefit_specified_accommodation_disregard_properties.py policyengine_uk/tests/test_pension_tax_allowance_supplied_total.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
