#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_specified_benefits_properties.py policyengine_uk/tests/test_adoption_childcare.py policyengine_uk/tests/test_childcare_grant.py policyengine_uk/tests/test_extended_childcare_term_share.py policyengine_uk/tests/test_london_childcare.py policyengine_uk/tests/test_september_cpi_uprating_properties.py policyengine_uk/tests/test_uc_claimant_elements_properties.py policyengine_uk/tests/test_uc_disabled_child_addition_properties.py policyengine_uk/tests/test_uc_health_element_after_freeze.py policyengine_uk/tests/test_uc_initial_transitional_element.py policyengine_uk/tests/test_uc_property_capital_mock.py policyengine_uk/tests/test_uc_responsible_carer_order.py policyengine_uk/tests/test_uc_unearned_benefits_properties.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
