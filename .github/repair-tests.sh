#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_capital_valuation_properties.py policyengine_uk/tests/test_council_tax_benefit_moved_by_reform.py policyengine_uk/tests/test_council_tax_reduction_maintenance_wpa.py policyengine_uk/tests/test_council_tax_reduction_tax_beside_a_trade.py policyengine_uk/tests/test_disability_awards_open_other_rules.py policyengine_uk/tests/test_household_energy_payment_income_measures.py policyengine_uk/tests/test_legacy_miscellaneous_income.py policyengine_uk/tests/test_notional_tax_basic_rate.py policyengine_uk/tests/test_pension_credit_tax_branch_reuse.py policyengine_uk/tests/test_scottish_second_adult_rebate_steps.py policyengine_uk/tests/test_tax_credit_covid_support_payment.py policyengine_uk/tests/test_winter_fuel_payment_charge_means_tests_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
