#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/council_tax policyengine_uk/tests/policy/baseline/gov/dwp/capital_valuation.yaml policyengine_uk/tests/policy/baseline/gov/dwp/cash_isa_capital.yaml policyengine_uk/tests/policy/baseline/gov/dwp/lifetime_isa_capital.yaml policyengine_uk/tests/policy/baseline/gov/dwp/housing_benefit policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax policyengine_uk/tests/policy/baseline/gov/hmrc/excise_integration.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/private_school_vat.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/gambling_duty -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 policyengine_uk/tests/test_capital_valuation_properties.py policyengine_uk/tests/test_lifetime_isa_capital.py policyengine_uk/tests/test_person_isa_capital.py policyengine_uk/tests/test_high_value_council_tax_surcharge_deferral.py policyengine_uk/tests/test_high_value_council_tax_surcharge_liability.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_uc_property_capital.py policyengine_uk/tests/test_pension_credit_reported_capital_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
