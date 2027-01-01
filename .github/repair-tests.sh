#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_capital_valuation_properties.py policyengine_uk/tests/test_young_carer_grant_shared.py policyengine_uk/tests/test_council_tax_reduction_severe_disability_family.py policyengine_uk/tests/test_ni_pip_actual_rates.py policyengine_uk/tests/test_removed_unread_benefit_disregard_parameters.py policyengine_uk/tests/test_state_pension_split_refresh.py policyengine_uk/tests/test_war_disablement_pension_basic_rates.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
