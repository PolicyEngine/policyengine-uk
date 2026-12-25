#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/code_health -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_look3605_fig.py policyengine_uk/tests/test_fiscal_partition.py policyengine_uk/tests/test_employment_income_tax_paid.py policyengine_uk/tests/test_part_2_capital_income_properties.py policyengine_uk/tests/test_pension_credit_carer_income_properties.py policyengine_uk/tests/test_council_tax_reduction_carer_income_properties.py policyengine_uk/tests/test_marriage_allowance_election_reforms.py policyengine_uk/tests/test_disable_simulated_benefits_carers.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_tax_credits_state_pension_step_one_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
