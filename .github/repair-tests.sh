#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_northern_ireland_start_properties.py policyengine_uk/tests/test_employer_ni_zero_rates.py policyengine_uk/tests/test_esa_income_universal_credit_claim_properties.py policyengine_uk/tests/test_income_support_premiums_and_spells.py policyengine_uk/tests/test_legacy_benefit_parameters.py policyengine_uk/tests/test_ni_before_uc.py policyengine_uk/tests/test_ni_class_4_sixteenth_birthday.py policyengine_uk/tests/test_ni_metadata_compat.py policyengine_uk/tests/test_ni_threshold_freeze.py policyengine_uk/tests/test_salary_sacrifice_ni_only.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
