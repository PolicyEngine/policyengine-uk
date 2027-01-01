#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_exempt_dwellings.py policyengine_uk/tests/test_energy_dataset_projection.py policyengine_uk/tests/test_energy_reset_coherence.py policyengine_uk/tests/test_housing_benefit_specified_accommodation_disregard_properties.py policyengine_uk/tests/test_owner_liable_homes.py policyengine_uk/tests/test_scottish_carer_supplement_uprating.py policyengine_uk/tests/test_scottish_council_tax_no_resident_discount.py policyengine_uk/tests/test_scottish_income_tax_rates.py policyengine_uk/tests/test_scottish_student_rebate.py policyengine_uk/tests/test_tax_band_scottish_properties.py policyengine_uk/tests/test_recalculation_counts.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
