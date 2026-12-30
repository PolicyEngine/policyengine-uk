#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_afip_uprating.py policyengine_uk/tests/test_capital_gains_projection.py policyengine_uk/tests/test_dividend_band_dates.py policyengine_uk/tests/test_growth_index_first_year.py policyengine_uk/tests/test_in_place_uprating_enum_tables.py policyengine_uk/tests/test_process_time_reforms.py policyengine_uk/tests/test_residential_property_uprating.py policyengine_uk/tests/test_savings_projection.py policyengine_uk/tests/test_september_cpi_uprating.py policyengine_uk/tests/test_student_loan_balance_uprating.py policyengine_uk/tests/test_water_uprating.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
