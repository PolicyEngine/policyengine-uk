#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pension_credit_guarantee_reform_projections.py policyengine_uk/tests/test_pension_credit_unclaimed_state_pension.py policyengine_uk/tests/test_pensioner_payment_qualifying_week.py policyengine_uk/tests/test_scottish_benefit_uprating.py policyengine_uk/tests/test_state_pension_rate_rounding.py policyengine_uk/tests/test_supplied_input_tightening.py policyengine_uk/tests/test_vehicle_tax_entered_none.py policyengine_uk/tests/test_council_tax_reduction_pensioner_children_tariff_properties.py policyengine_uk/tests/test_low_earners_pension_payment.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
