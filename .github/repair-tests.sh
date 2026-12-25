#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_claimant_not_own_child_properties.py policyengine_uk/tests/test_ctc_family_element.py policyengine_uk/tests/test_wtc_partner_exception.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py policyengine_uk/tests/test_working_tax_credit_eligibility_properties.py policyengine_uk/tests/test_uc_reg_60a_working_tax_credit_properties.py policyengine_uk/tests/test_claims_all_entitled_benefits.py policyengine_uk/tests/test_legacy_award_readers_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
