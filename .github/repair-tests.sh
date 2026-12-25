#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit policyengine_uk/tests/policy/baseline/gov/dwp/state_pension_age.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/housing_benefit_pensioner_history.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_personal_allowance_born_before_1938.py policyengine_uk/tests/test_income_tax_2015_parameters.py policyengine_uk/tests/test_annual_allowance_2015_16.py policyengine_uk/tests/test_cps_marriage_tax_reforms.py policyengine_uk/tests/test_cps_supplied_marriage_allowance.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_dividend_band_dates.py policyengine_uk/tests/test_income_tax_allocation.py policyengine_uk/tests/test_income_tax_parameter_aggregates.py policyengine_uk/tests/test_marriage_allowance_election_branches.py policyengine_uk/tests/test_gift_aid.py policyengine_uk/tests/test_fiscal_year_parameters.py policyengine_uk/tests/code_health/test_parameters_have_references.py policyengine_uk/tests/code_health/test_uprating_declarations.py policyengine_uk/tests/code_health/test_variables.py policyengine_uk/tests/code_health/test_changelog_fragments.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
