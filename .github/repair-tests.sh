#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_boarder_lodger_rent_properties.py policyengine_uk/tests/test_council_esa_components.py policyengine_uk/tests/test_council_tax_reduction_hospital_applicant.py policyengine_uk/tests/test_council_tax_reduction_shared_home_deductions.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_hospital_carer_order.py policyengine_uk/tests/test_legacy_means_test_income_from_capital_properties.py policyengine_uk/tests/test_non_dependant_spousal_maintenance.py policyengine_uk/tests/test_pension_credit_reported_capital_properties.py policyengine_uk/tests/test_scottish_ctr_looked_after_children.py policyengine_uk/tests/test_sure_start_saved_claims.py policyengine_uk/tests/test_welsh_ctr_miscellaneous_gift_aid.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
