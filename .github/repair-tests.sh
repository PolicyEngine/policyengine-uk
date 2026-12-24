#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests policyengine_uk/tests/policy/baseline/finance/benefit/family policyengine_uk/tests/policy/baseline/gov/local_authorities -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_blind_and_married_allowances.py policyengine_uk/tests/test_threshold_indexation.py policyengine_uk/tests/test_savings_starting_rate_indexation.py policyengine_uk/tests/test_income_tax_allocation.py policyengine_uk/tests/test_marriage_allowance_election_branches.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_income_tax_step_6_step_7_properties.py policyengine_uk/tests/test_ni_parameter_scales.py policyengine_uk/tests/test_current_law_reads.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
