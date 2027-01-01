#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_uc_and_hb_properties.py policyengine_uk/tests/test_housing_benefit_universal_credit_passport_properties.py policyengine_uk/tests/test_scottish_council_tax_no_resident_discount.py policyengine_uk/tests/test_uc_afip_housing_contribution_properties.py policyengine_uk/tests/test_uc_employed_earnings_parental_pay.py policyengine_uk/tests/test_uc_non_dep_pension_credit.py policyengine_uk/tests/test_uc_unearned_benefits_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
