#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_capital_gains_projection.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_energy_dataset_projection.py policyengine_uk/tests/test_growth_index_first_year.py policyengine_uk/tests/test_in_place_uprating_enum_tables.py policyengine_uk/tests/test_pension_age_projection_invariants.py policyengine_uk/tests/test_population_shares.py policyengine_uk/tests/test_rent_uprating.py policyengine_uk/tests/test_savings_income_uprating.py policyengine_uk/tests/test_september_cpi_uprating_properties.py policyengine_uk/tests/test_student_loan_existing_holder_projection.py policyengine_uk/tests/test_vat_named_spending_shares.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
