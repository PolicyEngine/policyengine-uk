#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap.yaml policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap_by_scheme.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/uc_deductions.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/uc_fixed_deductions.yaml policyengine_uk/tests/policy/baseline/gov/dwp/universal_credit/uc_initial_transitional_element.yaml policyengine_uk/tests/policy/reforms/scottish_budget/family_payments.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_universal_credit_deductions.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_abolish_benefit_cap_scenario.py policyengine_uk/tests/test_benefit_cap_reduction_applied_properties.py policyengine_uk/tests/test_benefit_cap_uc_and_hb_properties.py policyengine_uk/tests/test_uc_deductions.py policyengine_uk/tests/test_uc_deduction_flag_properties.py policyengine_uk/tests/test_uc_advance_repayment_properties.py policyengine_uk/tests/test_uc_rebalancing.py policyengine_uk/tests/test_program_registry.py policyengine_uk/tests/test_disable_simulated_benefits_benefit_cap.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
