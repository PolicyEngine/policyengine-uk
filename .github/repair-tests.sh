#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_energy_payment_liability.py policyengine_uk/tests/test_council_tax_disabled_band_reduction.py policyengine_uk/tests/test_energy_bills_rebate_northern_ireland_properties.py policyengine_uk/tests/test_energy_price_cap_parameters.py policyengine_uk/tests/test_household_energy_payment_income_measures.py policyengine_uk/tests/test_pensioner_cost_of_living_payment.py policyengine_uk/tests/test_scottish_second_adult_rebate_steps.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_recalculation_counts.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
