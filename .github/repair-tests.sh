#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/charges/child_benefit_hitc.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/child_benefit/opt_out.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/gift_aid.yaml policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests/income_tax_caused_by_earnings.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/step_6_step_7.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_h.py policyengine_uk/tests/test_higher_earner_order.py policyengine_uk/tests/test_rank_members.py policyengine_uk/tests/test_deterministic_variables.py policyengine_uk/tests/test_child_benefit_opt_out.py policyengine_uk/tests/test_adjusted_net_income_pension_relief.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
