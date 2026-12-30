from policyengine_uk.model_api import *
from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class claims_all_entitled_benefits(Variable):
    value_type = bool
    entity = BenUnit
    label = "Claims all eligible benefits"
    definition_period = YEAR
    documentation = (
        "Whether this family would claim any benefit it is entitled to. In "
        "hand-entered situations it is true where the benefit unit reports "
        "under £1 in total across the seven means-tested benefits the formula "
        "checks (Child Tax Credit, Working Tax Credit, Universal Credit, "
        "Housing Benefit, income-based JSA, Income Support and income-related "
        "ESA), and false where it reports £1 or more, in which case its "
        "reported benefits count as the complete set. A report counts "
        "after its award has ended, as an income-related ESA award does "
        "after its abolition: it records the family's claiming history. A Universal "
        "Credit report doesn't count where nobody could claim it yet "
        "(is_universal_credit_in_operation). In Northern Ireland in 2015-16 "
        "to 2017-18 before rollout, tax credit reports alone also leave "
        "working-age families free to claim the other benefits, but not the "
        "other tax credit. "
        "Council Tax "
        "Reduction, Pension Credit and Child Benefit are not among these "
        "seven: reporting only Pension Credit still leaves this flag true. In "
        "data-built simulations it is false for every family, so take-up of "
        "the benefits that read it follows reported claims. Datasets and "
        "situations can override it directly, except that Council Tax "
        "Reduction and Housing Benefit ignore it on data-built simulations."
    )

    def formula(benunit, period, parameters):
        # Survey runs keep main's result: no family is assumed to claim a
        # benefit it does not report, so would_claim_CTC, _WTC and _IS follow
        # reported claims (CTR and HB are reporters-only there anyway, d1390
        # and d1455). Main got there through a sum over the whole simulation,
        # which any reporting family made false for every family. Tested per
        # family instead, every non-reporting survey family would turn true
        # and claim tax credits and Income Support (PR 1831 review r6).
        if built_from_data(benunit.simulation):
            return benunit.filled_array(False)
        # Reporting under £1 across the seven benefits counts as reporting none.
        older_benefits = add(
            benunit,
            period,
            [
                "child_tax_credit_reported",
                "working_tax_credit_reported",
                "housing_benefit_reported",
                "jsa_income_reported",
                "income_support_reported",
                "esa_income_reported",
            ],
        )
        universal_credit = add(benunit, period, ["universal_credit_reported"])
        in_operation = benunit("is_universal_credit_in_operation", period)
        if 2015 <= period.start.year <= 2017 and not in_operation.all():
            # Tax credits can accompany a new working-age claim. Keep the
            # £1 test on the remaining reports, even for large tax credits.
            working_age = ~benunit("meets_pension_credit_age_conditions", period)
            other_reports = add(
                benunit,
                period,
                [
                    "housing_benefit_reported",
                    "jsa_income_reported",
                    "income_support_reported",
                    "esa_income_reported",
                ],
            )
            older_benefits = where(
                ~in_operation & working_age, other_reports, older_benefits
            )
        return older_benefits + universal_credit * in_operation < 1


def claims_unreported_tax_credits(benunit, period):
    """Whether the family claims a tax credit that it doesn't report.

    A report of one tax credit says that the family doesn't claim the other,
    even where it leaves the other benefits open. An entered
    claims_all_entitled_benefits says that it claims both.
    """
    name = "claims_all_entitled_benefits"
    claims = benunit(name, period)
    reports = ["child_tax_credit_reported", "working_tax_credit_reported"]
    one_reported = claims & (add(benunit, period, reports) >= 1)
    if not one_reported.any() or is_supplied_input(benunit, name, period, claims):
        return claims
    return claims & ~one_reported
