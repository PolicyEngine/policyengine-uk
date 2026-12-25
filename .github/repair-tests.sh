#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_savings_credit_eligibility.py policyengine_uk/tests/test_savings_credit_only_receipt_properties.py policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_housing_benefit_guarantee_credit_passport_properties.py policyengine_uk/tests/test_housing_benefit_savings_credit_only_properties.py policyengine_uk/tests/test_means_test_income_properties.py policyengine_uk/tests/test_pension_credit_prescribed_benefits_properties.py policyengine_uk/tests/test_pension_credit_statutory_pay_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
