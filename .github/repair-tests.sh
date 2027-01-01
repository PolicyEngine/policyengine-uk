#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_child_benefit_entered_payer.py policyengine_uk/tests/test_claimant_rent.py policyengine_uk/tests/test_ctr_younger_partner.py policyengine_uk/tests/test_home_values_entered_beside_others.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_recalculation_counts.py policyengine_uk/tests/test_uc_claimant_elements_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
