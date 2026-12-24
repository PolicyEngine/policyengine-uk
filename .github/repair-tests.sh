#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/severe_disability_commercial_premiums.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/foster_spare_bedroom.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/part_2_capital_income_ni.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/income_support policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/housing_benefit_earnings_disregards.yaml policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_weekly_profit.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_probe_p.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py policyengine_uk/tests/test_severe_disability_premium_properties.py policyengine_uk/tests/test_housing_benefit_earnings_disregard_properties.py policyengine_uk/tests/test_income_support_direct_inputs.py policyengine_uk/tests/test_part_2_capital_income_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
