#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc policyengine_uk/tests/policy/baseline/finance/tax policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests policyengine_uk/tests/policy/baseline/gov/dfe policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_income_tax_2015_parameters.py policyengine_uk/tests/test_child_benefit_charge_rounding_properties.py policyengine_uk/tests/test_gift_aid.py policyengine_uk/tests/test_income_concepts_properties.py policyengine_uk/tests/test_part_2_capital_income_properties.py policyengine_uk/tests/test_pension_annual_allowance_properties.py policyengine_uk/tests/test_legacy_means_test_income_from_capital_properties.py policyengine_uk/tests/test_adjusted_net_income_pension_relief.py policyengine_uk/tests/test_miscellaneous_loss_properties.py policyengine_uk/tests/test_trading_loss_properties.py policyengine_uk/tests/test_tax_band_scottish_properties.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_property_income_band_base_properties.py policyengine_uk/tests/test_employment_income_tax_paid.py policyengine_uk/tests/test_capital_gains_tax_components.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
