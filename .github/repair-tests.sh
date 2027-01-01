#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_carer_exemption_properties.py policyengine_uk/tests/test_budget_totals_pinned.py policyengine_uk/tests/test_carer_benefits_war_widows_pension.py policyengine_uk/tests/test_carer_support_payment_education_couples.py policyengine_uk/tests/test_legacy_carer_premium_properties.py policyengine_uk/tests/test_removed_carer_premium_parameter.py policyengine_uk/tests/test_scottish_carer_supplement_uprating.py policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_scottish_ctr_looked_after_children.py policyengine_uk/tests/test_scottish_limits_before_2017.py policyengine_uk/tests/test_scottish_student_rebate.py policyengine_uk/tests/test_scottish_welsh_ctr_income.py policyengine_uk/tests/test_uc_responsible_carer_order.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_recalculation_counts.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
