#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_hospital_carer_order.py policyengine_uk/tests/test_benefit_cap_lha_scheme_split_properties.py policyengine_uk/tests/test_disability_awards_open_other_rules.py policyengine_uk/tests/test_ni_pip_loss.py policyengine_uk/tests/test_severe_disability_addition_properties.py policyengine_uk/tests/test_state_pension_split_storage.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
