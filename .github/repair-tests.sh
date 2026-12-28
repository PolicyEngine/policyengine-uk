#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_oxford_council_tax_reduction_band_limits.py policyengine_uk/tests/test_wales_childcare_offer_exact_limit.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_reported_legacy_award_screening.py policyengine_uk/tests/test_payee_of_couple.py policyengine_uk/tests/test_uc_single_claim_properties.py policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_ni_disability_mitigation.py policyengine_uk/tests/test_young_carer_grant.py policyengine_uk/tests/test_hbai_negative_income_properties.py policyengine_uk/tests/test_energy_bills_rebate_hbai_properties.py policyengine_uk/tests/test_northern_ireland_energy_payment_properties.py policyengine_uk/tests/test_council_tax_reduction_uc_deductions_properties.py policyengine_uk/tests/test_uc_legacy_closure_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
