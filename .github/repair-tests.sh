#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/income policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/universal_credit.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit.yaml policyengine_uk/tests/policy/baseline/gov/dwp/universal_credit/uc_first_reclaim.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_tax_deduction.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_devolved_working_age.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/scottish_uc_childcare_cap_dates.yaml policyengine_uk/tests/policy/baseline/gov/social_security_scotland/scottish_child_payment.yaml policyengine_uk/tests/policy/baseline/gov/treasury policyengine_uk/tests/policy/reforms/parametric/basic_income/basic_income.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_state_pension_properties.py policyengine_uk/tests/test_scottish_uc_childcare_cap_dates.py policyengine_uk/tests/test_council_tax_reduction_tax_deduction_properties.py policyengine_uk/tests/test_council_tax_reduction_devolved_working_age_properties.py policyengine_uk/tests/test_cost_of_living_payment_properties.py policyengine_uk/tests/test_energy_bills_rebate_council_tax_reduction_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
