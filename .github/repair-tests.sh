#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_employer_ni_zero_rate_consumers.py policyengine_uk/tests/test_esa_income_pension_age_properties.py policyengine_uk/tests/test_income_support_gate_reads_claimant_or_partner_awards.py policyengine_uk/tests/test_legacy_award_work_properties.py policyengine_uk/tests/test_ni_awards.py policyengine_uk/tests/test_ni_class_4_properties.py policyengine_uk/tests/test_ni_health_and_social_care_levy.py policyengine_uk/tests/test_ni_shared_social_rent.py policyengine_uk/tests/test_salary_sacrifice_ni_measure_properties.py policyengine_uk/tests/test_vat_grossing_legacy.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
