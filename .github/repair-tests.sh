#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_grace_period.py policyengine_uk/tests/test_capital_gains_projection.py policyengine_uk/tests/test_childcare_birthday_terms.py policyengine_uk/tests/test_council_tax_reduction_wales_childcare_tax_credits.py policyengine_uk/tests/test_dfe_childcare_student_support_properties.py policyengine_uk/tests/test_foster_children_free_hours.py policyengine_uk/tests/test_housing_benefit_childcare_properties.py policyengine_uk/tests/test_income_tax_allocation.py policyengine_uk/tests/test_move_values.py policyengine_uk/tests/test_pension_credit_child_amount_tax_credit_properties.py policyengine_uk/tests/test_scottish_child_payment_changes_within_year.py policyengine_uk/tests/test_state_pension_split_storage.py policyengine_uk/tests/test_tax_credit_covid_support_payment.py policyengine_uk/tests/test_tax_credits_rounding.py policyengine_uk/tests/test_uc_health_element_on_demand.py policyengine_uk/tests/test_uc_qualifying_young_person_neutralised_benefits.py policyengine_uk/tests/test_working_tax_credit_exact_hours.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
