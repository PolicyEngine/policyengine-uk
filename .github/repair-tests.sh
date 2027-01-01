#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_grace_period.py policyengine_uk/tests/test_council_tax_reduction_young_person_properties.py policyengine_uk/tests/test_scottish_student_rebate.py policyengine_uk/tests/test_uc_disabled_child_addition_properties.py policyengine_uk/tests/test_uc_state_pension_properties.py policyengine_uk/tests/test_council_tax_reduction_devolved_working_age_properties.py policyengine_uk/tests/test_oxford_council_tax_reduction_universal_credit_properties.py policyengine_uk/tests/test_student_support_child_net_income.py policyengine_uk/tests/test_uc_lodger_child_extended_benefit_unit_properties.py policyengine_uk/tests/test_benefit_cap_maternity_allowance_properties.py policyengine_uk/tests/test_dfe_childcare_student_support_properties.py policyengine_uk/tests/test_scottish_uc_childcare_cap_dates.py policyengine_uk/tests/test_uc_earnings_deductions_properties.py policyengine_uk/tests/test_uc_tax_free_childcare_choice.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
