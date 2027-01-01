#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_september_student_reduction.py policyengine_uk/tests/test_childcare_funding_rates.py policyengine_uk/tests/test_esa_income_universal_credit_claim_properties.py policyengine_uk/tests/test_lha_uc_maximum.py policyengine_uk/tests/test_september_cpi_uprating.py policyengine_uk/tests/test_uc_childcare_work_condition_properties.py policyengine_uk/tests/test_uc_deductions.py policyengine_uk/tests/test_uc_health_draw.py policyengine_uk/tests/test_uc_income_tax_properties.py policyengine_uk/tests/test_uc_property_capital.py policyengine_uk/tests/test_uc_renter_exemption_properties.py policyengine_uk/tests/test_uc_transitional_protection.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
