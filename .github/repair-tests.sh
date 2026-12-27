#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_excise_schedules.py policyengine_uk/tests/test_low_earners_pension_payment.py policyengine_uk/tests/test_maintenance_loan_at_parents_home.py policyengine_uk/tests/test_maintenance_loan_parent_evidence.py policyengine_uk/tests/test_support_for_mortgage_interest_is_not_income.py policyengine_uk/tests/test_support_for_mortgage_interest_non_dependants.py policyengine_uk/tests/test_support_for_mortgage_interest_owners.py policyengine_uk/tests/test_support_for_mortgage_interest_pence.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
