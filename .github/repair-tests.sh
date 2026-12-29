#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_tax_deduction_properties.py policyengine_uk/tests/test_cps_marriage_tax_reforms.py policyengine_uk/tests/test_deterministic_variables.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_gift_aid_charge.py policyengine_uk/tests/test_guardians_allowance.py policyengine_uk/tests/test_higher_earner_order.py policyengine_uk/tests/test_household_child_benefit_charge_families.py policyengine_uk/tests/test_income_tax_step_6_step_7_properties.py policyengine_uk/tests/test_joint_charge_roles.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_low_earners_pension_payment.py policyengine_uk/tests/test_marriage_allowance_election_branches.py policyengine_uk/tests/test_marriage_allowance_election_reforms.py policyengine_uk/tests/test_marriage_allowance_properties.py policyengine_uk/tests/test_payroll_report_with_other_income.py policyengine_uk/tests/test_statutory_paternity_pay_income_tax_properties.py policyengine_uk/tests/test_structural_reform_periods.py policyengine_uk/tests/test_supplied_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
