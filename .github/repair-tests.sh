#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_and_ctr_pension_age_properties.py policyengine_uk/tests/test_childcare_costs_of_much_younger_partner.py policyengine_uk/tests/test_council_tax_reduction_devolved_working_age_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_unlisted_carers.py policyengine_uk/tests/test_ctr_working_age_hospital_severe.py policyengine_uk/tests/test_entered_couple_age_gap.py policyengine_uk/tests/test_isa_income_consumers.py policyengine_uk/tests/test_newham_study_entries.py policyengine_uk/tests/test_pension_contribution_deduction_rate_properties.py policyengine_uk/tests/test_savings_credit_eligibility.py policyengine_uk/tests/test_stopped_carer_targets.py policyengine_uk/tests/test_uc_september_scottish_reduction.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
