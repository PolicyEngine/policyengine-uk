#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/jsa_contrib/assessed_awards.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/code_health/test_ukmod_country_report_citations.py policyengine_uk/tests/code_health/test_changelog_fragments.py policyengine_uk/tests/test_jsa_contrib_rate_labels.py policyengine_uk/tests/test_dwp_published_rates.py policyengine_uk/tests/test_parameter_metadata.py policyengine_uk/tests/test_parameter_descriptions.py policyengine_uk/tests/test_ctc_family_element.py policyengine_uk/tests/test_income_support_earnings_disregard_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
