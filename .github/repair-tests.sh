#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_maintenance_wpa.py policyengine_uk/tests/test_qualifying_young_person_income_support_properties.py policyengine_uk/tests/code_health/test_changelog_fragments.py policyengine_uk/tests/test_variable_units.py policyengine_uk/tests/test_pension_credit_carer_addition_rates.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_council_tax_reduction_tax_deduction_properties.py policyengine_uk/tests/test_carer_support_payment_education_couples.py policyengine_uk/tests/test_current_law_reads.py policyengine_uk/tests/code_health/test_docs_toc.py policyengine_uk/tests/test_pension_credit_uprating.py policyengine_uk/tests/test_northern_ireland_benefit_cap_payment_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
