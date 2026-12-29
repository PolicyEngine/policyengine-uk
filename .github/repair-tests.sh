#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_tax_credits_income_fractions.py policyengine_uk/tests/test_tax_credits_statutory_pay.py policyengine_uk/tests/test_total_income_net_pay_properties.py policyengine_uk/tests/test_trading_loss_properties.py policyengine_uk/tests/test_uc_childcare_work_condition_properties.py policyengine_uk/tests/test_uc_coronavirus_uplift.py policyengine_uk/tests/test_uc_employed_earnings_parental_pay.py policyengine_uk/tests/test_uc_incapacity_income.py policyengine_uk/tests/test_uc_statutory_pay_properties.py policyengine_uk/tests/test_uc_unearned_benefits_properties.py policyengine_uk/tests/test_wales_childcare_offer_exact_limit.py policyengine_uk/tests/test_wales_childcare_offer_income_sources.py policyengine_uk/tests/test_war_disablement_pension_basic_rates.py policyengine_uk/tests/test_war_widows_pension.py policyengine_uk/tests/test_weekly_overlaps.py policyengine_uk/tests/test_winter_heating_payment_properties.py policyengine_uk/tests/test_wtc_partner_exception.py policyengine_uk/tests/test_young_carer_grant.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
