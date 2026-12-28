#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_income_tax_allocation.py policyengine_uk/tests/test_income_tax_allocation_recalculates.py policyengine_uk/tests/test_income_tax_parameter_aggregates.py policyengine_uk/tests/test_labour_supply_couples.py policyengine_uk/tests/test_maintenance_loan_at_parents_home.py policyengine_uk/tests/test_marriage_allowance_boundary_cases.py policyengine_uk/tests/test_marriage_allowance_cps_switch.py policyengine_uk/tests/test_marriage_allowance_election_branches.py policyengine_uk/tests/test_marriage_allowance_election_reforms.py policyengine_uk/tests/test_marriage_allowance_least_liability_properties.py policyengine_uk/tests/test_marriage_allowance_properties.py policyengine_uk/tests/test_marriage_allowance_rounding_increment.py policyengine_uk/tests/test_marriage_allowance_tax_reduction_properties.py policyengine_uk/tests/test_participation_correctness.py policyengine_uk/tests/test_payroll_report_with_other_income.py policyengine_uk/tests/test_pension_credit_notional_class2.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
