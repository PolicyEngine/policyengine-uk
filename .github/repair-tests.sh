#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_additional_person.py policyengine_uk/tests/test_carer_trading_reform.py policyengine_uk/tests/test_carers_allowance_mixed_earnings_precision.py policyengine_uk/tests/test_council_tax_disabled_band_reduction.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_disable_simulated_benefits_winter_heating.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py policyengine_uk/tests/test_legacy_carer_premium_properties.py policyengine_uk/tests/test_pension_credit_carer_addition_rates.py policyengine_uk/tests/test_removed_marriage_allowance_eligible_bands_parameter.py policyengine_uk/tests/test_scottish_carer_supplement_uprating.py policyengine_uk/tests/test_sure_start_saved_claims.py policyengine_uk/tests/test_vehicle_excise_duty_from_april_2027.py policyengine_uk/tests/test_young_carer_grant_dates.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
