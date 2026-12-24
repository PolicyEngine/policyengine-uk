#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit policyengine_uk/tests/policy/baseline/finance/tax/income_tax/scottish_threshold_freeze.yaml policyengine_uk/tests/policy/baseline/gov/dft policyengine_uk/tests/policy/baseline/gov/hmrc/student_loans policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_cpi_rpi_outturn.py policyengine_uk/tests/test_economic_assumption_horizon.py policyengine_uk/tests/test_price_base_year.py policyengine_uk/tests/test_uc_tax_free_childcare_choice.py policyengine_uk/tests/test_lagged_series.py policyengine_uk/tests/test_september_cpi_uprating.py policyengine_uk/tests/test_ahc_deflator.py policyengine_uk/tests/test_childcare_funding_rates.py policyengine_uk/tests/test_fuel_duty_schedule.py policyengine_uk/tests/test_rail_fare_index.py policyengine_uk/tests/test_bus_fare_parameters.py policyengine_uk/tests/test_absolute_poverty_reference_year.py policyengine_uk/tests/test_absolute_poverty_fye2011_line.py policyengine_uk/tests/test_scottish_income_tax_rates.py policyengine_uk/tests/test_import_obr_forecasts.py policyengine_uk/tests/test_company_car_benefit.py policyengine_uk/tests/code_health/test_changelog_fragments.py policyengine_uk/tests/code_health/test_uprating_declarations.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
