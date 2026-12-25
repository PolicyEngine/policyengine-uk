#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/work_related_requirements policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/income/income_floor policyengine_uk/tests/policy/baseline/finance/income/minimum_wage.yaml policyengine_uk/tests/policy/baseline/finance/income/apprentice_minimum_wage.yaml policyengine_uk/tests/policy/baseline/finance/income/minimum_wage_category.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_earnings_thresholds.py policyengine_uk/tests/test_fiscal_year_parameters.py policyengine_uk/tests/test_minimum_wage_rates.py policyengine_uk/tests/test_minimum_wage_projection.py policyengine_uk/tests/test_import_obr_forecasts.py policyengine_uk/tests/test_ni_metadata_compat.py policyengine_uk/tests/test_parameter_metadata.py policyengine_uk/tests/test_uc_work_related_groups_properties.py policyengine_uk/tests/test_uc_minimum_income_floor_properties.py policyengine_uk/tests/test_carers_allowance_earnings_limit_projection.py policyengine_uk/tests/test_esa_permitted_work_nlw_reforms.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
