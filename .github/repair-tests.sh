#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_body.py policyengine_uk/tests/test_best_start_foods_early_years.py policyengine_uk/tests/test_cost_of_living_payment_february_2023_award.py policyengine_uk/tests/test_payee_of_couple.py policyengine_uk/tests/test_payee_support_component.py policyengine_uk/tests/test_income_support_benefits_counted.py policyengine_uk/tests/test_income_support_premiums_and_spells.py policyengine_uk/tests/test_income_support_esa_entered_directly.py policyengine_uk/tests/test_uc_incapacity_income.py policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_council_tax_reduction_wales_childcare_tax_credits.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
