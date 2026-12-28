#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_sda_overlapping_benefits.py policyengine_uk/tests/test_pension_credit_war_pension_properties.py policyengine_uk/tests/test_carer_benefits_war_widows_pension.py policyengine_uk/tests/test_uc_incapacity_income.py policyengine_uk/tests/test_income_support_benefits_counted.py policyengine_uk/tests/test_benefit_cap_specified_benefits_properties.py policyengine_uk/tests/test_foster_children_free_hours.py policyengine_uk/tests/test_wales_childcare_offer_income_sources.py policyengine_uk/tests/test_wtc_partner_exception.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
