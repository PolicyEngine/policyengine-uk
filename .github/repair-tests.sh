#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_weekly_profit.yaml policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_pension_contribution_deduction_rate.yaml policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_earnings_limit.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_k1.py policyengine_uk/tests/test_carers_allowance_class_1_precision.py policyengine_uk/tests/test_carers_allowance_mixed_earnings_precision.py policyengine_uk/tests/test_carers_allowance_earnings_taper.py::test_trading_profit_uses_days_before_the_taper policyengine_uk/tests/test_carers_allowance_earnings_taper.py::test_annual_earnings_reforms_override_trading_profit policyengine_uk/tests/test_carers_allowance_earnings_taper.py::test_a_reform_masking_annual_earnings_reaches_each_household policyengine_uk/tests/test_carers_allowance_earnings_taper.py::test_a_reform_of_the_label_keeps_profit_on_the_days_of_the_year policyengine_uk/tests/test_carers_allowance_earnings_taper.py::test_a_scenarios_own_annual_amount_keeps_52_weeks policyengine_uk/tests/test_carers_allowance_earnings_taper.py::test_a_reform_of_the_earnings_rules_keeps_profit_on_the_days_of_the_year policyengine_uk/tests/test_carers_allowance_earnings_taper.py::test_the_weekly_test_follows_a_reform_of_the_annual_earnings ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
