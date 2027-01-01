#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_lha_scheme_split_properties.py policyengine_uk/tests/test_disability_awards_open_other_rules.py policyengine_uk/tests/test_ni_pip_loss.py policyengine_uk/tests/test_scottish_ctr_boundaries.py policyengine_uk/tests/test_severe_disability_premium_properties.py policyengine_uk/tests/test_uc_coronavirus_uplift.py policyengine_uk/tests/test_uc_health_warnings.py policyengine_uk/tests/test_uc_qualifying_young_person_existing_benefits_properties.py policyengine_uk/tests/test_uc_transitional_protection.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
