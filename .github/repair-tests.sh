#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family policyengine_uk/tests/policy/baseline/gov/dwp/tax_credits policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit policyengine_uk/tests/policy/baseline/gov/dfe policyengine_uk/tests/policy/baseline/gov/social_security_scotland policyengine_uk/tests/policy/baseline/gov/hmrc/tax_free_childcare policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_tax_credits_in_own_right.py policyengine_uk/tests/test_wtc_partner_exception.py policyengine_uk/tests/test_working_tax_credit_eligibility_properties.py policyengine_uk/tests/test_ctc_family_element.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py policyengine_uk/tests/test_claims_all_entitled_benefits.py policyengine_uk/tests/test_tax_credits_automatic_award_identity.py policyengine_uk/tests/test_reported_legacy_award_screening.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_uc_reg_60a_working_tax_credit_properties.py policyengine_uk/tests/test_claimant_not_own_child_properties.py policyengine_uk/tests/test_best_start_foods_early_years.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
