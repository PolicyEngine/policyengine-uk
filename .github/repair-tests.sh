#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_afip_uprating.py policyengine_uk/tests/test_council_tax_benefit_sources.py policyengine_uk/tests/test_council_tax_reduction_devolved_working_age_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_unlisted_carers.py policyengine_uk/tests/test_dividend_band_dates.py policyengine_uk/tests/test_extended_childcare_term_share.py policyengine_uk/tests/test_oxford_council_tax_reduction_band_limits.py policyengine_uk/tests/test_rent_uprating.py policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_scottish_top_rate.py policyengine_uk/tests/test_uc_lodger_child_extended_benefit_unit_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
