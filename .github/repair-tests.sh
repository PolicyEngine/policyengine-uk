#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/excise_integration.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/private_school_vat.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_dfe_childcare_student_support_properties.py policyengine_uk/tests/test_company_car_benefit.py policyengine_uk/tests/test_adjusted_net_income_pension_relief.py policyengine_uk/tests/test_entity_contract.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_fiscal_partition.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
