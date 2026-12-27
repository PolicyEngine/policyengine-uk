#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_esa_income_means_test.py policyengine_uk/tests/test_benefit_cap_northern_ireland_start_properties.py policyengine_uk/tests/test_ni_full_year_director_2022.py policyengine_uk/tests/test_tax_credits_statutory_pay.py policyengine_uk/tests/test_tv_licence_from_april_2027.py policyengine_uk/tests/test_winter_heating_qualifying_week.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py policyengine_uk/tests/test_wtc_partner_exception.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_claimant_or_partner_awards_entered_directly.py policyengine_uk/tests/test_current_law_reads.py policyengine_uk/tests/test_esa_income_held_outside_award.py policyengine_uk/tests/test_program_registry.py policyengine_uk/tests/test_tv_licence_transition.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
