#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_carer_exemption_properties.py policyengine_uk/tests/test_carer_support_payment.py policyengine_uk/tests/test_carers_allowance_earnings_limit_properties.py policyengine_uk/tests/test_council_tax_reduction_applicant_properties.py policyengine_uk/tests/test_council_tax_reduction_devolved_working_age_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_child_disability_premium_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_unlisted_carers.py policyengine_uk/tests/test_council_tax_reduction_uc_deductions_properties.py policyengine_uk/tests/test_energy_bills_rebate_council_tax_reduction_properties.py policyengine_uk/tests/test_legacy_carer_premium_properties.py policyengine_uk/tests/test_pension_age_severe_disability_premium_properties.py policyengine_uk/tests/test_scottish_carer_supplement_award_weeks_properties.py policyengine_uk/tests/test_severe_disability_premium_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
