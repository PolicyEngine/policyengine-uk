#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_blind_and_married_allowances.py policyengine_uk/tests/test_claimant_or_partner_awards_entered_directly.py policyengine_uk/tests/test_couple_periods.py policyengine_uk/tests/test_entered_directly_lifecycle.py policyengine_uk/tests/test_income_support_esa_entered_directly.py policyengine_uk/tests/test_payee_of_couple.py policyengine_uk/tests/test_tax_credit_entered_elements.py policyengine_uk/tests/test_wtc_partner_exception.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
