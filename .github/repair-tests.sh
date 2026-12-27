#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_adoption_childcare.py policyengine_uk/tests/test_basic_income_means_tests.py policyengine_uk/tests/test_childcare_costs_of_much_younger_partner.py policyengine_uk/tests/test_employer_ni_age_within_year.py policyengine_uk/tests/test_foster_childcare_grant.py policyengine_uk/tests/test_uc_childcare_charges.py policyengine_uk/tests/test_uc_housing_18_to_21.py policyengine_uk/tests/test_uc_responsible_carer_order.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
