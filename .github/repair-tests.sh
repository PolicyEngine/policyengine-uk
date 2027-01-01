#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_trading_reform.py policyengine_uk/tests/test_disable_simulated_benefits_carers.py policyengine_uk/tests/test_ni_class_4_properties.py policyengine_uk/tests/test_statutory_parental_pay_calculated.py policyengine_uk/tests/test_carers_allowance_care_charges.py policyengine_uk/tests/test_esa_takeup_benchmark.py policyengine_uk/tests/test_ni_pip_loss.py policyengine_uk/tests/test_uc_statutory_pay_properties.py policyengine_uk/tests/test_employer_ni_age_within_year.py policyengine_uk/tests/test_ni_class_4_profits_properties.py policyengine_uk/tests/test_sdlt_statutory_commencement_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
