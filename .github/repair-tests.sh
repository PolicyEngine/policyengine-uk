#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_childcare_charges.py policyengine_uk/tests/test_uc_employed_earnings_parental_pay.py policyengine_uk/tests/test_uc_mixed_periods.py policyengine_uk/tests/test_uc_september_findings.py policyengine_uk/tests/test_ctr_younger_partner.py policyengine_uk/tests/test_disability_awards_open_other_rules.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
