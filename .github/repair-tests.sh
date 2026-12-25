#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/household/marginal_tax_rate.yaml policyengine_uk/tests/policy/baseline/household/marginal_tax_rate_wrt_employer_cost.yaml policyengine_uk/tests/policy/baseline/finance/income policyengine_uk/tests/policy/baseline/gov/hmrc/private_school_vat.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_quick_final.py policyengine_uk/tests/test_employer_ni_comparison_inputs.py policyengine_uk/tests/test_current_law_reads.py policyengine_uk/tests/test_marginal_rate_precision.py policyengine_uk/tests/test_marginal_rates_hold_behavioural_responses.py policyengine_uk/tests/test_labour_supply_response_baseline.py policyengine_uk/tests/test_salary_sacrifice_ni_only.py policyengine_uk/tests/test_salary_sacrifice_needs_pay_properties.py policyengine_uk/tests/test_salary_sacrifice_ni_measure_properties.py policyengine_uk/tests/test_ni_secondary_threshold.py policyengine_uk/tests/test_employer_ni_zero_rate_consumers.py policyengine_uk/tests/test_employer_ni_fixed_cost_properties.py policyengine_uk/tests/test_company_car_benefit.py policyengine_uk/tests/test_population_shares.py policyengine_uk/tests/test_capital_share_components.py policyengine_uk/tests/test_scenario_modifier_inputs.py policyengine_uk/tests/test_direct_modifier_inputs.py policyengine_uk/tests/test_capital_gains_responses.py policyengine_uk/tests/test_bonus_sacrifice_properties.py policyengine_uk/tests/test_ni_class_1_age_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
