#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_s1.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_input_records.py policyengine_uk/tests/test_carers_allowance_care_charges.py policyengine_uk/tests/test_employment_income_tax_paid.py policyengine_uk/tests/test_employment_income_tax_paid_projection.py policyengine_uk/tests/test_isa_accounting.py policyengine_uk/tests/test_lifetime_isa_capital.py policyengine_uk/tests/test_uprating_inputs_reach_data.py policyengine_uk/tests/test_best_start_foods_early_years.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
