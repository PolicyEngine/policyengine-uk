#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/historical_2015_parameters.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/child_benefit policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/charges policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/bracketized_liability policyengine_uk/tests/code_health -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_income_tax_2015_parameters.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_child_benefit_opt_out.py policyengine_uk/tests/test_child_benefit_charge_rounding_properties.py policyengine_uk/tests/test_tax_band_scottish_properties.py policyengine_uk/tests/test_gift_aid.py policyengine_uk/tests/test_deterministic_variables.py policyengine_uk/tests/test_adjusted_net_income_pension_relief.py policyengine_uk/tests/test_income_tax_allocation.py policyengine_uk/tests/test_income_tax_parameter_aggregates.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
