#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_severe_disability_afcs_properties.py policyengine_uk/tests/test_tax_credits_statutory_pay.py policyengine_uk/tests/test_wtc_partner_exception.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py policyengine_uk/tests/test_ctc_family_element.py policyengine_uk/tests/test_tax_credits_pension_credit_passport_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
