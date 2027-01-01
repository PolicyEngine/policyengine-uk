#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_claims_all_entitled_benefits.py policyengine_uk/tests/test_council_tax_reduction_wales_childcare_tax_credits.py policyengine_uk/tests/test_esa_income_pension_age_properties.py policyengine_uk/tests/test_legacy_award_work_properties.py policyengine_uk/tests/test_legacy_miscellaneous_income.py policyengine_uk/tests/test_pension_credit_child_amount_tax_credit_properties.py policyengine_uk/tests/test_pension_credit_income_losses.py policyengine_uk/tests/test_pension_credit_tax_branch_reuse.py policyengine_uk/tests/test_pensioner_cost_of_living_payment.py policyengine_uk/tests/test_tax_credit_birth_reductions.py policyengine_uk/tests/test_tax_credits_income_fractions.py policyengine_uk/tests/test_tax_credits_statutory_pay.py policyengine_uk/tests/test_uc_qualifying_young_person_neutralised_benefits.py policyengine_uk/tests/test_wtc_disabled_worker.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
