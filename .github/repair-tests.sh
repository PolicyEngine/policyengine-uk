#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_cares_for_severely_disabled_person_properties.py policyengine_uk/tests/test_disability_awards_open_other_rules.py policyengine_uk/tests/test_enhanced_disability_premium_properties.py policyengine_uk/tests/test_ni_pip_actual_rates.py policyengine_uk/tests/test_pip_points_mixed_people.py policyengine_uk/tests/test_uc_advance_repayment_properties.py policyengine_uk/tests/test_uc_claimant_elements_properties.py policyengine_uk/tests/test_uc_deduction_flag_properties.py policyengine_uk/tests/test_uc_employed_earnings_parental_pay.py policyengine_uk/tests/test_uc_health_element_on_demand.py policyengine_uk/tests/test_uc_initial_transitional_element.py policyengine_uk/tests/test_uc_non_dep_pension_credit.py policyengine_uk/tests/test_uc_rebalancing.py policyengine_uk/tests/test_uc_single_claim_properties.py policyengine_uk/tests/test_uc_unearned_benefits_properties.py policyengine_uk/tests/test_war_disablement_pension_basic_rates.py policyengine_uk/tests/test_recalculation_counts.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
