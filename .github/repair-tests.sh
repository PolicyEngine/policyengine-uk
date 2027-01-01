#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_childcare_birthday_receiving.py policyengine_uk/tests/test_extended_childcare_term_share.py policyengine_uk/tests/test_student_contribution_sharing.py policyengine_uk/tests/test_uc_first_reclaim.py policyengine_uk/tests/test_uc_uplift_deductions.py policyengine_uk/tests/test_council_tax_reduction_pensioner_children_tariff_properties.py policyengine_uk/tests/test_scottish_child_payment_baby_bonus.py policyengine_uk/tests/test_uc_carer_element_award_properties.py policyengine_uk/tests/test_uc_qualifying_young_person_existing_benefits_properties.py policyengine_uk/tests/test_childcare_costs_of_much_younger_partner.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_student_loan_balance_uprating.py policyengine_uk/tests/test_uc_health_element_after_freeze.py policyengine_uk/tests/test_uc_work_related_groups_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
