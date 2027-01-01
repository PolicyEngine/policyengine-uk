#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_owned_land.py policyengine_uk/tests/test_carer_part_year.py policyengine_uk/tests/test_carers_allowance_mixed_earnings_precision.py policyengine_uk/tests/test_council_tax_reduction_hospital_applicant.py policyengine_uk/tests/test_council_tax_reduction_severe_disability_family.py policyengine_uk/tests/test_housing_benefit_accommodation_dates.py policyengine_uk/tests/test_housing_benefit_guarantee_credit_passport_properties.py policyengine_uk/tests/test_housing_benefit_pension_age_properties.py policyengine_uk/tests/test_housing_benefit_wtc_disregard_segments.py policyengine_uk/tests/test_oxford_council_tax_reduction_band_limits.py policyengine_uk/tests/test_severe_disability_hospital_patient.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
