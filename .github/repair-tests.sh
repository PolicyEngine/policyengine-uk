#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_property_wealth_components.py policyengine_uk/tests/test_consumption_vat_split.py policyengine_uk/tests/test_disable_simulated_benefits_esa_holder.py policyengine_uk/tests/test_removed_esa_higher_earnings_limit_parameter.py policyengine_uk/tests/test_split_depth.py policyengine_uk/tests/test_uc_disabled_child_addition_properties.py policyengine_uk/tests/test_input_carry_over.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
