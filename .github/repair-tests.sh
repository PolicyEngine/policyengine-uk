#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_benefit_lists.py policyengine_uk/tests/test_carer_additional_person.py policyengine_uk/tests/test_carers_allowance_earnings_limit_properties.py policyengine_uk/tests/test_council_tax_reduction_devolved_working_age_properties.py policyengine_uk/tests/test_council_tax_reduction_prescribed_benefits_properties.py policyengine_uk/tests/test_disable_simulated_benefits_carers.py policyengine_uk/tests/test_legacy_carer_premium_properties.py policyengine_uk/tests/test_scottish_carer_supplement_uprating.py policyengine_uk/tests/test_student_loan_tax_return.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
