#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_income_support_mixed_age_income.py policyengine_uk/tests/test_housing_benefit_wtc_disregard_segments.py policyengine_uk/tests/test_income_support_gate_reads_claimant_or_partner_awards.py policyengine_uk/tests/test_qualifying_young_person_income_support_properties.py policyengine_uk/tests/test_tax_credits_income_fractions.py policyengine_uk/tests/test_tax_credits_state_pension_step_one_properties.py policyengine_uk/tests/test_uc_qualifying_young_person_neutralised_benefits.py policyengine_uk/tests/test_wtc_claim_history.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
