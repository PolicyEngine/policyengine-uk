#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/non_dep_deduction policyengine_uk/tests/policy/baseline/finance/tax/income_tax/scottish_threshold_freeze.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_price_base_year.py policyengine_uk/tests/test_cpi_rpi_outturn.py policyengine_uk/tests/test_economic_assumption_horizon.py policyengine_uk/tests/test_uc_tax_free_childcare_choice.py policyengine_uk/tests/test_construction_reform_wrappers.py policyengine_uk/tests/test_later_inputs_reach_grown_years.py policyengine_uk/tests/test_capital_gains_projection.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
