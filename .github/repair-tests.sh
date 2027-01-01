#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_support_payment.py policyengine_uk/tests/test_carers_allowance_pension_contribution_deduction_rate_properties.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_housing_benefit_capital_threshold_history.py policyengine_uk/tests/test_housing_benefit_lha_bedroom_dates.py policyengine_uk/tests/test_housing_benefit_protected_allowance_uprating.py policyengine_uk/tests/test_housing_benefit_wtc_disregard.py policyengine_uk/tests/test_lha_published_rates.py policyengine_uk/tests/test_rent_of_sharers_boarders_and_lodgers_properties.py policyengine_uk/tests/test_uc_responsible_carer_order.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
