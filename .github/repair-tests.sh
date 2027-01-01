#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_band_d_reform_amounts.py policyengine_uk/tests/test_council_tax_reduction_applicant_properties.py policyengine_uk/tests/test_council_tax_reduction_hospital_applicant.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_unstated_benefit.py policyengine_uk/tests/test_council_tax_reduction_wales_childcare_tax_credits.py policyengine_uk/tests/test_english_council_tax_joint_liability.py policyengine_uk/tests/test_later_inputs_reach_grown_years.py policyengine_uk/tests/test_rail_usage_uprating.py policyengine_uk/tests/test_scottish_carer_supplement_uprating.py policyengine_uk/tests/test_water_bills_growth.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
