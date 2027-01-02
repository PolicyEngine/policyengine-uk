#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_lha_scheme_split_properties.py policyengine_uk/tests/test_housing_benefit_universal_credit_passport_properties.py policyengine_uk/tests/test_uc_advance_repayment_properties.py policyengine_uk/tests/test_uc_claimant_elements_properties.py policyengine_uk/tests/test_uc_deductions.py policyengine_uk/tests/test_uc_first_reclaim.py policyengine_uk/tests/test_uc_income_from_capital_properties.py policyengine_uk/tests/test_uc_mixed_periods.py policyengine_uk/tests/test_uc_qualifying_young_person_existing_benefits_properties.py policyengine_uk/tests/test_uc_responsible_carer_order.py policyengine_uk/tests/test_uc_shared_non_dependant_claim_properties.py policyengine_uk/tests/test_uc_unearned_miscellaneous_income_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
