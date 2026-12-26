#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_i4c.py policyengine_uk/tests/test_statutory_parental_pay_calculated.py policyengine_uk/tests/test_parental_pay_eligibility.py policyengine_uk/tests/test_parental_pay_periods.py policyengine_uk/tests/test_pension_credit_tax_branch_reuse.py policyengine_uk/tests/test_uc_statutory_pay_properties.py policyengine_uk/tests/test_budget_programs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
