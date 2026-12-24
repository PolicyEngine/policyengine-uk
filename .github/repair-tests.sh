#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/working_age_lcw_and_supplied_uc.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_rebalancing.py policyengine_uk/tests/test_uc_health_warnings.py policyengine_uk/tests/test_uc_health_element_after_freeze.py policyengine_uk/tests/test_uc_health_element_freeze.py policyengine_uk/tests/test_from_reform_modifier.py policyengine_uk/tests/test_scenario_modifier_inputs.py policyengine_uk/tests/test_construction_reform_wrappers.py policyengine_uk/tests/test_subsample.py policyengine_uk/tests/test_stored_draw_core_route.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_input_records.py policyengine_uk/tests/test_labour_supply_response_baseline.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
