#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_resident_parent.py policyengine_uk/tests/test_esa_income_non_dependants_simulation.py policyengine_uk/tests/test_housing_benefit_universal_credit_passport_properties.py policyengine_uk/tests/test_lha_mobile_homes_properties.py policyengine_uk/tests/test_non_dependant_deduction_properties.py policyengine_uk/tests/test_scottish_uc_childcare_cap_dates.py policyengine_uk/tests/test_uc_childcare_dates.py policyengine_uk/tests/test_uc_company_owner_axiom_parity.py policyengine_uk/tests/test_uc_earned_income_before_work_allowance_properties.py policyengine_uk/tests/test_uc_health_draw.py policyengine_uk/tests/test_uc_incapacity_income.py policyengine_uk/tests/test_uc_lodger_child_extended_benefit_unit_properties.py policyengine_uk/tests/test_uc_qualifying_young_person_existing_benefits_properties.py policyengine_uk/tests/test_uc_renter_exemption_properties.py policyengine_uk/tests/test_uc_tax_free_childcare_choice.py policyengine_uk/tests/test_uc_work_related_groups_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
