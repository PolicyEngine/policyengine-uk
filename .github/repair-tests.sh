#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_child_tax_credit_school_leaver_routes_properties.py policyengine_uk/tests/test_childcare_critical_worker_income_limit.py policyengine_uk/tests/test_childcare_grant_projection.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_unstated_benefit.py policyengine_uk/tests/test_dfe_childcare_student_support_properties.py policyengine_uk/tests/test_foster_childcare_grant.py policyengine_uk/tests/test_housing_benefit_wtc_disregard.py policyengine_uk/tests/test_ni_disability_mitigation.py policyengine_uk/tests/test_scottish_uc_childcare_cap_dates.py policyengine_uk/tests/test_severe_disability_premium_properties.py policyengine_uk/tests/test_tax_credits_automatic_award_identity.py policyengine_uk/tests/test_tax_credits_previous_year_income.py policyengine_uk/tests/test_tax_credits_withdrawal_rate.py policyengine_uk/tests/test_uc_childcare_work_condition_properties.py policyengine_uk/tests/test_wales_childcare_offer_exact_limit.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
