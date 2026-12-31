#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/uc_shared_non_dependant_claim.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/claimant_family_scheme.yaml policyengine_uk/tests/policy/reforms/nov_2025_budget/income_source_tax_rates.yaml policyengine_uk/tests/policy/reforms/nov_2025_budget/income_tax_freeze.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/student_loans/student_loan_repayment.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/council_tax/high_value_council_tax_surcharge.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/stamp_duty/annualised_main_residence_sdlt.yaml policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_cared_for_person.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/child_element/uc_is_child_born_before_child_limit.yaml policyengine_uk/tests/policy/baseline/gov/dfe/targeted_childcare_entitlement/meets_tax_credit_criteria_for_targeted_childcare_entitlement.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
