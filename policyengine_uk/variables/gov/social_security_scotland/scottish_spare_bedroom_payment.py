from policyengine_uk.model_api import *


class scottish_spare_bedroom_payment(Variable):
    value_type = float
    entity = BenUnit
    label = "Scottish Discretionary Housing Payment for a spare bedroom"
    documentation = (
        "The Discretionary Housing Payment that a council in Scotland makes "
        "to a social tenant to make up what the spare bedroom reduction takes "
        "from Universal Credit or Housing Benefit. It equals the fall in the "
        "award paid, so it leaves out what the benefit cap would have taken "
        "anyway. Only a tenant who still has an award that helps with rent "
        "can get it: one whose Universal Credit or Housing Benefit the "
        "reduction takes to nil gets nothing. It has been funded in full since "
        "1 April 2014. In 2013-14 only part of the loss was funded, which the "
        "model leaves out. Other Discretionary Housing "
        "Payments are not in the model. In Northern Ireland the model leaves "
        "the rent whole instead."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "would_claim_scottish_spare_bedroom_payment"
    reference = (
        "https://www.legislation.gov.uk/uksi/2001/1167/regulation/2",
        "https://www.legislation.gov.uk/uksi/2001/1167/regulation/5",
        "https://www.legislation.gov.uk/asp/2018/9/section/88",
        "https://www.legislation.gov.uk/ssi/2014/298/made",
    )

    def formula(benunit, period, parameters):
        gov = parameters(period).gov
        share = gov.social_security_scotland.spare_bedroom_payment.share
        country = benunit.household("country", period)
        in_scotland = country == country.possible_values.SCOTLAND
        if share == 0 or not in_scotland.any():
            return benunit.empty_array()

        # Each part reads its own scheme's cap only if that scheme has something
        # to make up: a supplied cap total may cover one scheme and not the other.
        uc_reduction = in_scotland * where(
            benunit("universal_credit", period) > 0,
            benunit("uc_spare_bedroom_reduction", period),
            0,
        )
        hb_reduction = in_scotland * where(
            benunit("housing_benefit", period) > 0,
            benunit("housing_benefit_spare_bedroom_reduction", period),
            0,
        )
        payment = benunit.empty_array()

        def loss(reduction, cap_reduction):
            """The fall in the award paid. cap_reduction is what the benefit
            cap takes with an amount added to the award."""
            capped_anyway = cap_reduction(reduction) - cap_reduction(0)
            return max_(reduction - capped_anyway, 0)

        if uc_reduction.any():
            uc_excess = benunit("uc_benefit_cap_welfare_benefits", period) - benunit(
                "uc_benefit_cap", period
            )
            childcare = benunit("uc_childcare_element", period)
            payment = payment + loss(
                uc_reduction,
                lambda added: max_(max_(uc_excess + added, 0) - childcare, 0),
            )
        if hb_reduction.any():
            hb_excess = benunit("benefit_cap_welfare_benefits", period) - benunit(
                "housing_benefit_benefit_cap", period
            )
            award = benunit("housing_benefit_pre_benefit_cap", period)
            minimum = gov.dwp.housing_benefit.minimum_weekly_amount * WEEKS_IN_YEAR
            payment = payment + loss(
                hb_reduction,
                lambda added: min_(
                    max_(hb_excess + added, 0), max_(award + added - minimum, 0)
                ),
            )
        return share * payment
