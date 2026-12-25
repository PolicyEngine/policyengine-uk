#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_carer_exemption_properties.py policyengine_uk/tests/test_council_tax_benefit_moved_by_reform.py policyengine_uk/tests/test_housing_benefit_earnings_disregard_properties.py policyengine_uk/tests/test_pension_credit_child_amount_tax_credit_properties.py policyengine_uk/tests/test_uc_legacy_closure_properties.py policyengine_uk/tests/test_wtc_partner_exception.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
