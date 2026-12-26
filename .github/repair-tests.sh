#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit policyengine_uk/tests/policy/baseline/finance/benefit/family/income_support/statutory_pay.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/pensions/statutory_pay_pension_relief.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_i4e.py policyengine_uk/tests/test_statutory_parental_pay_calculated.py policyengine_uk/tests/test_parental_pay_eligibility.py policyengine_uk/tests/test_parental_pay_periods.py policyengine_uk/tests/test_uc_work_related_groups_properties.py policyengine_uk/tests/test_tax_credits_statutory_pay.py policyengine_uk/tests/test_pension_credit_statutory_pay_properties.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_state_pension_split_storage.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_statutory_paternity_pay_income_tax_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
