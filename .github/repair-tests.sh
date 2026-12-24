#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/contrib/policyengine/employer_ni policyengine_uk/tests/policy/baseline/gov/hmrc/national_insurance policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/benefits_in_kind policyengine_uk/tests/policy/baseline/gov/hmrc/pensions policyengine_uk/tests/policy/baseline/household/marginal_tax_rate_wrt_employer_cost.yaml policyengine_uk/tests/policy/baseline/finance/income policyengine_uk/tests/policy/baseline/gov/hmrc/private_school_vat.yaml policyengine_uk/tests/policy/baseline/gov/dfe/care_to_learn -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_employer_ni_comparison_inputs.py policyengine_uk/tests/test_employer_ni_class_1a_incidence.py policyengine_uk/tests/test_current_law_reads.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_direct_modifier_inputs.py policyengine_uk/tests/test_scenario_modifier_inputs.py policyengine_uk/tests/test_marginal_rates_hold_behavioural_responses.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
