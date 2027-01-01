#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_childcare_birthday_terms.py policyengine_uk/tests/test_director_birthday.py policyengine_uk/tests/test_maintenance_loan_own_pay.py policyengine_uk/tests/test_pension_index_ends_on_its_own_year.py policyengine_uk/tests/test_tax_credit_boundaries.py policyengine_uk/tests/test_tax_credits_pension_credit_passport_properties.py policyengine_uk/tests/test_tax_credits_withdrawal_rate.py policyengine_uk/tests/test_working_tax_credit_eligibility_properties.py policyengine_uk/tests/test_household_subset.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
