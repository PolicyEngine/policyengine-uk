#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_low_earners_pension_payment.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_uc_unearned_miscellaneous_income_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_child_disability_premium_properties.py policyengine_uk/tests/test_high_value_council_tax_surcharge_additional_home.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
