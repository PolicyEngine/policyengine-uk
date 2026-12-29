#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_child_benefit_charge_parents_only.py policyengine_uk/tests/test_child_benefit_opt_out.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_higher_earner_order.py policyengine_uk/tests/test_joint_charge_roles.py policyengine_uk/tests/test_marriage_allowance_election_branches.py policyengine_uk/tests/test_payroll_report_with_other_income.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
