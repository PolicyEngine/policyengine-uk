#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_oxford_council_tax_reduction_universal_credit_properties.py policyengine_uk/tests/test_pension_credit_earnings_disregard_properties.py policyengine_uk/tests/test_pension_credit_prescribed_benefits_properties.py policyengine_uk/tests/test_sda_overlapping_benefits.py policyengine_uk/tests/test_uc_incapacity_income.py policyengine_uk/tests/test_wales_childcare_offer_income_sources.py policyengine_uk/tests/test_wtc_partner_exception.py policyengine_uk/tests/test_current_law_reads.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
