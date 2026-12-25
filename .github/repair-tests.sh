#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_and_ctr_pension_age_properties.py policyengine_uk/tests/test_benefit_cap_lha_scheme_split_properties.py policyengine_uk/tests/test_benefit_cap_maternity_allowance_properties.py policyengine_uk/tests/test_benefit_cap_specified_benefits_properties.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_budget_totals_pinned.py policyengine_uk/tests/test_carer_support_payment_education_couples.py policyengine_uk/tests/test_child_benefit_school_leaver_routes_properties.py policyengine_uk/tests/test_construction_reform_wrappers.py policyengine_uk/tests/test_council_tax_reduction_carer_income_properties.py policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
