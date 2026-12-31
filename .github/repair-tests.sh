#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_lha_scheme_split_properties.py policyengine_uk/tests/test_pension_tax_allowance_universal_credit.py policyengine_uk/tests/test_uc_company_owner_properties.py policyengine_uk/tests/test_uc_health_element_after_freeze.py policyengine_uk/tests/test_uc_minimum_income_floor_properties.py policyengine_uk/tests/test_uc_responsible_carer_order.py policyengine_uk/tests/test_uc_work_related_groups_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
