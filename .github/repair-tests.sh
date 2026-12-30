#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/code_health/test_stored_draw_reads.py policyengine_uk/tests/test_benefit_cap_specified_benefits_properties.py policyengine_uk/tests/test_council_tax_benefit_moved_by_reform.py policyengine_uk/tests/test_dated_reform_routes.py policyengine_uk/tests/test_income_support_esa_entered_directly.py policyengine_uk/tests/test_scenario_modifier_inputs.py policyengine_uk/tests/test_stored_draw_input_source.py policyengine_uk/tests/test_uc_claimant_elements_properties.py policyengine_uk/tests/test_uc_health_element_freeze.py policyengine_uk/tests/test_uc_rebalancing.py policyengine_uk/tests/test_unrelated_household_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
