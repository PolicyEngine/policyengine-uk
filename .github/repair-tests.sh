#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family policyengine_uk/tests/policy/baseline/gov/dwp/tax_credits policyengine_uk/tests/policy/baseline/gov/dfe/targeted_childcare_entitlement policyengine_uk/tests/policy/baseline/gov/hmrc/tax_free_childcare -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_wtc_disabled_worker.py policyengine_uk/tests/test_wtc_partner_exception.py policyengine_uk/tests/test_working_tax_credit_eligibility_properties.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_tax_credits_rounding.py policyengine_uk/tests/test_tax_credit_boundaries.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py policyengine_uk/tests/test_housing_benefit_wtc_disregard.py policyengine_uk/tests/test_severe_disability_afcs_properties.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_exact_limits_hold.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
