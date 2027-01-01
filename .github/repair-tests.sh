#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_state_pension_split_type.py policyengine_uk/tests/test_uc_qualifying_young_person_existing_benefits_properties.py policyengine_uk/tests/test_winter_heating_qualifying_week.py policyengine_uk/tests/test_reported_pension_projection.py policyengine_uk/tests/test_claimant_or_partner_awards_entered_directly.py policyengine_uk/tests/test_entered_couple_age_gap.py policyengine_uk/tests/test_pension_credit_carer_income_properties.py policyengine_uk/tests/test_pension_tax_allowance_properties.py policyengine_uk/tests/test_state_pension_computed_export.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
