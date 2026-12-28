#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_marriage_allowance_cps_switch.py policyengine_uk/tests/test_reform_representations.py policyengine_uk/tests/test_scottish_child_payment_baby_bonus.py policyengine_uk/tests/test_split_depth.py policyengine_uk/tests/test_structural_reform_periods.py policyengine_uk/tests/test_tax_credits_income_fractions.py policyengine_uk/tests/test_tax_credits_income_pennies.py policyengine_uk/tests/test_tax_credits_previous_year_income.py policyengine_uk/tests/test_vehicle_excise_duty_from_2015.py policyengine_uk/tests/test_wtc_disabled_worker.py policyengine_uk/tests/test_wtc_partner_exception.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
