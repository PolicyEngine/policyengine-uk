#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/isa/lifetime_isa_withdrawal_charge.yaml policyengine_uk/tests/policy/baseline/gov/dfe/travel_grant/travel_grant.yaml policyengine_uk/tests/policy/baseline/gov/social_security_scotland/best_start_grant.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_child_benefit_after_leaving_ends.py policyengine_uk/tests/test_start_up_and_leave_end.py policyengine_uk/tests/test_travel_grant_paid_once.py policyengine_uk/tests/test_maternity_pay_paid_once.py policyengine_uk/tests/test_property_purchase_taxed_once.py policyengine_uk/tests/test_isa_accounting.py policyengine_uk/tests/test_uc_minimum_income_floor_properties.py policyengine_uk/tests/test_child_benefit_school_leaver_routes_properties.py policyengine_uk/tests/test_uc_statutory_pay_properties.py policyengine_uk/tests/test_benefit_cap_maternity_allowance_properties.py policyengine_uk/tests/test_property_transaction_tax_purchase_properties.py policyengine_uk/tests/test_sdlt_counted_once_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
