#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_carer_exemption_properties.py policyengine_uk/tests/test_carer_support_payment.py policyengine_uk/tests/test_carers_allowance_earnings_taper.py policyengine_uk/tests/test_disable_simulated_benefits_carers.py policyengine_uk/tests/test_income_support_esa_entered_directly.py policyengine_uk/tests/test_maternity_pay_paid_once.py policyengine_uk/tests/test_scottish_benefit_uprating.py policyengine_uk/tests/test_scottish_council_tax_no_resident_discount.py policyengine_uk/tests/test_scottish_second_adult_rebate_steps.py policyengine_uk/tests/test_sda_overlapping_benefits.py policyengine_uk/tests/test_young_carer_grant.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
