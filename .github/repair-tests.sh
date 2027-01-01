#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_disable_simulated_benefits_carers.py policyengine_uk/tests/test_scottish_benefit_uprating.py policyengine_uk/tests/test_severe_disability_addition_properties.py policyengine_uk/tests/test_uc_deduction_flag_properties.py policyengine_uk/tests/test_uc_initial_transitional_element.py policyengine_uk/tests/test_uc_single_claim_properties.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
