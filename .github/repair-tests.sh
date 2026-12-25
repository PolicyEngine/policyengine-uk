#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/esa_income/esa_income_remunerative_work.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/national_insurance/class_1/ni_class_1_employer_full_year_director.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/national_insurance/class_1/ni_class_1_full_year_director_2023.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/national_insurance policyengine_uk/tests/policy/baseline/contrib/policyengine/employer_ni policyengine_uk/tests/policy/baseline/household/marginal_tax_rate_wrt_employer_cost.yaml policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_earnings_limit.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_j1.py policyengine_uk/tests/test_ni_full_year_director_years.py policyengine_uk/tests/test_ni_full_year_director_2022.py policyengine_uk/tests/test_employee_ni_age_within_year.py policyengine_uk/tests/test_carers_allowance_care_charges.py policyengine_uk/tests/test_employer_ni_fixed_cost_properties.py policyengine_uk/tests/test_employer_ni_zero_rate_consumers.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/code_health/test_parameters_have_references.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
