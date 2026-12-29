#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/aggregate_impact/test_aggregate_impact_guard.py policyengine_uk/tests/test_benefit_cap_maternity_allowance_properties.py policyengine_uk/tests/test_carers_allowance_earnings_taper.py policyengine_uk/tests/test_contributory_esa_assessed_award.py policyengine_uk/tests/test_cps_marriage_tax_reforms.py policyengine_uk/tests/test_disable_simulated_benefits.py policyengine_uk/tests/test_hbai_property_income_properties.py policyengine_uk/tests/test_housing_benefit_segment_masks.py policyengine_uk/tests/test_input_dataframe_export.py policyengine_uk/tests/test_ni_disability_mitigation.py policyengine_uk/tests/test_pension_credit_housing_deductions.py policyengine_uk/tests/test_scottish_welsh_ctr_income.py policyengine_uk/tests/test_subsample.py policyengine_uk/tests/test_tax_credits_income_fractions.py policyengine_uk/tests/test_trading_allowance_claim_status_data_year.py policyengine_uk/tests/test_uc_legacy_closure_properties.py policyengine_uk/tests/test_uc_reg_60a_working_tax_credit_properties.py policyengine_uk/tests/test_wtc_disabled_worker.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
