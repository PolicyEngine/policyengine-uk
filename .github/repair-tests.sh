#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_start_up_and_leave_end.py policyengine_uk/tests/test_tax_credit_boundaries.py policyengine_uk/tests/test_tax_free_childcare_dates.py policyengine_uk/tests/test_temporary_awards.py policyengine_uk/tests/test_trading_loss_properties.py policyengine_uk/tests/test_uc_carer_element_award_properties.py policyengine_uk/tests/test_uc_childcare_charges.py policyengine_uk/tests/test_uc_disabled_child_addition_properties.py policyengine_uk/tests/test_uc_first_reclaim.py policyengine_uk/tests/test_uc_initial_transitional_element.py policyengine_uk/tests/test_uc_tax_free_childcare_choice.py policyengine_uk/tests/test_working_parent_hours_leave.py policyengine_uk/tests/published_benefit_rates.py policyengine_uk/tests/test_benefit_cap_lha_scheme_split_properties.py policyengine_uk/tests/test_benefit_cap_maternity_allowance_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
