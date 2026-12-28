#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/test_scottish_capability_commencement.py policyengine_uk/tests/test_basic_income_means_tests.py policyengine_uk/tests/test_benefit_cap_and_ctr_pension_age_properties.py policyengine_uk/tests/test_benefit_unit_non_dependant_properties.py policyengine_uk/tests/test_boarder_lodger_rent_properties.py policyengine_uk/tests/test_capital_valuation_properties.py policyengine_uk/tests/test_carer_support_payment_education_couples.py policyengine_uk/tests/test_child_disability_payment_exemption.py policyengine_uk/tests/test_childcare_costs_of_much_younger_partner.py policyengine_uk/tests/test_claims_all_entitled_benefits.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
