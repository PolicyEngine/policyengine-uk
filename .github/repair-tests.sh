#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dfe policyengine_uk/tests/policy/baseline/gov/hmrc/tax_free_childcare policyengine_uk/tests/policy/baseline/finance/benefit/family/legacy_award_readers/extended_childcare_entitlement.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_foster_sweep.py policyengine_uk/tests/test_foster_children_free_hours.py policyengine_uk/tests/test_working_parent_hours_leave.py policyengine_uk/tests/test_parameter_metadata.py policyengine_uk/tests/test_variable_code_sharing.py policyengine_uk/tests/test_variable_units.py policyengine_uk/tests/test_variable_module_release.py policyengine_uk/tests/test_claimant_or_partner_documentation.py policyengine_uk/tests/test_childcare_birthday_terms.py policyengine_uk/tests/test_childcare_birthday_receiving.py policyengine_uk/tests/test_targeted_childcare_guarantee_credit_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
