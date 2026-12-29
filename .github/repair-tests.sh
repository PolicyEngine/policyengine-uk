#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/income/uc_earnings_deductions.yaml policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests/income_tax_caused_by_earnings.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/allowances/is_allowance_eligible.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/charges/child_benefit_charge_entered_payer.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/gift_aid.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_tax_deduction.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_child_benefit_charge_parents_only.py policyengine_uk/tests/test_child_benefit_entered_payer.py policyengine_uk/tests/test_child_benefit_opt_out.py policyengine_uk/tests/test_cps_marriage_tax_reforms.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_guardians_allowance.py policyengine_uk/tests/test_household_child_benefit_charge_families.py policyengine_uk/tests/test_joint_charge_roles.py policyengine_uk/tests/test_low_earners_pension_payment.py policyengine_uk/tests/test_marriage_allowance_election_reforms.py policyengine_uk/tests/test_payroll_report_with_other_income.py policyengine_uk/tests/test_structural_reform_periods.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
