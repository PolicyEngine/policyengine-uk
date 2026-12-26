#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dfe policyengine_uk/tests/policy/baseline/gov/scottish_government/funded_early_learning_childcare.yaml policyengine_uk/tests/policy/baseline/household/demographic/early_years_term_share_before_school.yaml policyengine_uk/tests/policy/baseline/finance/income/apprentice_minimum_wage.yaml policyengine_uk/tests/policy/integration/entitledto_scenarios.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/aggregate_impact/test_aggregate_impact_childcare_provenance.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_childcare_birthday_receiving.py policyengine_uk/tests/test_childcare_birthday_terms.py policyengine_uk/tests/test_childcare_entitlement_floor_properties.py policyengine_uk/tests/test_childcare_funding_rates.py policyengine_uk/tests/test_childcare_supplied_amounts.py policyengine_uk/tests/test_dfe_childcare_student_support_properties.py policyengine_uk/tests/test_early_years_school_start.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_extended_childcare_term_share.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_targeted_childcare_guarantee_credit_properties.py policyengine_uk/tests/test_two_year_old_places_exact_limit.py policyengine_uk/tests/test_working_parent_hours_by_term.py policyengine_uk/tests/test_working_parent_hours_leave.py policyengine_uk/tests/zz/test_zz_check.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
