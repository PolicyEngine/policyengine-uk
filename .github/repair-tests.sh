#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/income policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit policyengine_uk/tests/policy/baseline/gov/dfe/extended_childcare_entitlement policyengine_uk/tests/policy/baseline/gov/hmrc/tax_free_childcare policyengine_uk/tests/policy/baseline/finance/benefit/family/esa_income policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_overlapping_benefits.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_look.py policyengine_uk/tests/test_uc_earnings_thresholds.py policyengine_uk/tests/test_minimum_wage_projection.py policyengine_uk/tests/test_legacy_benefit_parameters.py policyengine_uk/tests/test_carers_allowance_earnings_limit_projection.py policyengine_uk/tests/test_esa_permitted_work_nlw_reforms.py policyengine_uk/tests/test_removed_esa_higher_earnings_limit_parameter.py policyengine_uk/tests/test_parameter_metadata.py policyengine_uk/tests/test_dfe_childcare_student_support_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
