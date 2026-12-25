#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dfe/extended_childcare_entitlement policyengine_uk/tests/policy/baseline/gov/dfe/travel_grant/travel_grant.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_start_up_and_leave_end.py policyengine_uk/tests/test_child_benefit_after_leaving_ends.py policyengine_uk/tests/test_travel_grant_paid_once.py policyengine_uk/tests/test_maternity_pay_paid_once.py policyengine_uk/tests/test_property_purchase_taxed_once.py policyengine_uk/tests/test_tax_credits_statutory_pay.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_input_records.py policyengine_uk/tests/test_employment_income_tax_paid_projection.py policyengine_uk/tests/test_payroll_report_with_other_income.py policyengine_uk/tests/test_uc_minimum_income_floor_properties.py policyengine_uk/tests/test_qualifying_young_person_terminal_date_properties.py policyengine_uk/tests/test_tax_free_childcare_dates.py policyengine_uk/tests/test_lifetime_isa_capital.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
