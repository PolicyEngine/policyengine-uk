#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/tax_credits policyengine_uk/tests/policy/baseline/gov/dfe/targeted_childcare_entitlement policyengine_uk/tests/policy/baseline/finance/benefit/family/tax_credits.yaml policyengine_uk/tests/policy/baseline/finance/benefit/means_tests_young_person_income.yaml policyengine_uk/tests/policy/baseline/gov/dwp/tax_credits_state_pension_step_one.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/deductions/payroll_giving.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/isa/isa_income.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_checker_probe.py policyengine_uk/tests/test_isa_income_contract.py policyengine_uk/tests/test_tax_credits_state_pension_step_one_properties.py policyengine_uk/tests/code_health/test_uprating_declarations.py policyengine_uk/tests/code_health/test_no_engine_time_randomness.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
