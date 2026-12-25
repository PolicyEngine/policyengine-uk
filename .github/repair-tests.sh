#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_targeted_childcare_guarantee_credit_properties.py policyengine_uk/tests/test_fiscal_partition.py policyengine_uk/tests/test_marriage_allowance_cps_switch.py policyengine_uk/tests/test_disable_simulated_benefits.py policyengine_uk/tests/test_child_benefit_charge_rounding_properties.py policyengine_uk/tests/code_health/test_docs_toc.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_structural_reform_periods.py policyengine_uk/tests/code_health/test_simulation_methods_defined_once.py policyengine_uk/tests/test_young_carer_grant.py policyengine_uk/tests/code_health/test_no_generic_child_adult_flags.py policyengine_uk/tests/code_health/test_stored_draw_reads.py policyengine_uk/tests/code_health/test_household_benefits_in_government_spending.py policyengine_uk/tests/code_health/test_uprating_declarations.py policyengine_uk/tests/code_health/test_variables.py policyengine_uk/tests/code_health/test_input_variable_definitions.py policyengine_uk/tests/test_scottish_child_payment_baby_bonus.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
