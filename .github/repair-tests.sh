#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_wales_childcare_offer_income_sources.py policyengine_uk/tests/test_scottish_uc_childcare_cap_dates.py policyengine_uk/tests/test_childcare_birthday_terms.py policyengine_uk/tests/test_uc_responsible_carer_order.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_supplied_input_tightening.py policyengine_uk/tests/test_housing_benefit_wtc_disregard.py policyengine_uk/tests/test_council_tax_reduction_uc_deductions_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
