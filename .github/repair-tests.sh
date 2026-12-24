#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_check_380.py policyengine_uk/tests/code_health/test_parameters_have_references.py policyengine_uk/tests/code_health/test_labour_supply_parameters_are_read.py policyengine_uk/tests/code_health/test_energy_price_level.py policyengine_uk/tests/test_parameter_descriptions.py policyengine_uk/tests/test_parameter_metadata.py policyengine_uk/tests/test_build_metadata.py policyengine_uk/tests/test_carers_allowance_earnings_taper.py policyengine_uk/tests/test_triple_lock_statutory_inputs.py policyengine_uk/tests/test_triple_lock_outturn.py policyengine_uk/tests/test_domestic_rates_uprating.py policyengine_uk/tests/test_pension_credit_child_amount_tax_credit_properties.py policyengine_uk/tests/test_sdlt_counted_once_properties.py policyengine_uk/tests/test_capital_gains_response_default.py policyengine_uk/tests/test_private_school_vat_receipts.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
