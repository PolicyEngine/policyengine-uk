#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_support_payment_education_couples.py policyengine_uk/tests/test_hb_esa_claims.py policyengine_uk/tests/test_ni_secondary_threshold.py policyengine_uk/tests/test_young_carer_grant_dates.py policyengine_uk/tests/test_council_tax_reduction_pensioner_unlisted_carers.py policyengine_uk/tests/test_legacy_carer_premium_properties.py policyengine_uk/tests/test_removed_carer_premium_parameter.py policyengine_uk/tests/test_carers_allowance_class_1_precision.py policyengine_uk/tests/test_exact_income_limits.py policyengine_uk/tests/test_ni_scale_equivalence.py policyengine_uk/tests/test_young_carer_grant.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
