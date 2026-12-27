#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_wales_childcare_tax_credits.py policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_tax_credit_covid_support_payment.py policyengine_uk/tests/test_tax_credits_automatic_award_identity.py policyengine_uk/tests/test_tax_credits_income_pennies.py policyengine_uk/tests/test_tax_credits_pension_credit_passport_properties.py policyengine_uk/tests/test_tax_credits_state_pension_step_one_properties.py policyengine_uk/tests/test_tax_credits_withdrawal_rate.py -k 'not the_taper_starts_at_the_penny' ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
