#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit policyengine_uk/tests/policy/baseline/finance/benefit/family/esa_income policyengine_uk/tests/policy/baseline/gov/dwp/universal_credit -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_probe.py policyengine_uk/tests/test_removed_unread_benefit_disregard_parameters.py policyengine_uk/tests/test_removed_universal_credit_rollout_rate_parameter.py policyengine_uk/tests/test_removed_carer_premium_parameter.py policyengine_uk/tests/test_removed_esa_higher_earnings_limit_parameter.py policyengine_uk/tests/test_removed_marriage_allowance_eligible_bands_parameter.py policyengine_uk/tests/test_removed_obr_elasticities_parameter.py policyengine_uk/tests/test_removed_state_pension_age_parameters.py policyengine_uk/tests/test_bus_fare_parameters.py policyengine_uk/tests/test_dated_reform_routes.py::test_a_path_the_model_does_not_define_is_rejected policyengine_uk/tests/test_dated_reform_routes.py::test_a_parameter_added_by_a_structural_reform_in_the_tuple_can_be_set policyengine_uk/tests/test_dated_reform_routes.py::test_a_failed_change_leaves_the_system_as_it_was policyengine_uk/tests/test_dated_reform_routes.py::test_a_failed_override_batch_applies_none_of_its_overrides policyengine_uk/tests/test_dated_reform_routes.py::test_scenario_apply_adds_to_the_changes_a_simulation_already_has ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
