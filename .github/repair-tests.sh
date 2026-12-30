#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap/benefit_cap_specified_benefits.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/code_health/test_cached_arrays_not_written_in_place.py policyengine_uk/tests/test_construction_reform_wrappers.py policyengine_uk/tests/test_dataframe_dataset.py policyengine_uk/tests/test_economic_assumption_horizon.py policyengine_uk/tests/test_isa_income_contract.py policyengine_uk/tests/test_stored_draw_consumers.py policyengine_uk/tests/test_subsample.py policyengine_uk/tests/test_uc_health_draw.py policyengine_uk/tests/test_uc_health_element_on_demand.py policyengine_uk/tests/test_uc_standard_allowance_uplift.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
