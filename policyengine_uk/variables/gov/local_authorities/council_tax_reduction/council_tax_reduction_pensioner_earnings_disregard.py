from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income._additional_earnings import (
    remunerative_work_hours,
    wtc_30_hour_element_applies,
)
from policyengine_uk.variables.household.demographic.country import Country


class council_tax_reduction_pensioner_earnings_disregard(Variable):
    value_type = float
    entity = BenUnit
    label = "Council Tax Reduction pensioner earnings disregard"
    documentation = (
        "Sums disregarded from the net earnings of a pension-age applicant and "
        "partner under the national Council Tax Reduction rules for "
        "pensioners in England, Wales and Scotland. The weekly standard is "
        "£25 for a lone parent, £20 where the applicant or partner meets "
        "paragraph 5(1), £10 for an ordinary couple and £5 otherwise, capped "
        "at net earnings. The additional amount is £17.10, or £37.10 in "
        "Scotland from 6 April 2020 to 4 April 2021. The applicant must meet "
        "the scheme's work condition and have enough net earnings to cover "
        "the standard and additional amounts. The model applies the scheme's "
        "pension contribution deduction through council_tax_reduction_net_earnings. "
        "The calculation omits pensioner childcare charges, protected "
        "disability awards, carer, occupational and exempt work deductions."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/4",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/19",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/3",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/13",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/2",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/33",
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/3",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.local_authorities
        england = p.england.council_tax_reduction.pensioners.earnings_disregard
        wales = p.wales.council_tax_reduction.pensioners.earnings_disregard
        scotland = p.scotland.council_tax_reduction.pensioners.earnings_disregard
        country = benunit.household("country", period)
        in_england = country == Country.ENGLAND
        in_wales = country == Country.WALES
        in_scotland = country == Country.SCOTLAND

        def national(amount):
            return select(
                [in_wales, in_scotland],
                [wales[amount], scotland[amount]],
                default=england[amount],
            )

        # The applicant's and partner's earnings. A household head who applies
        # alone (council_tax_reduction_head_applies_alone) is a single person
        # with no partner or children.
        net_earnings = benunit("council_tax_reduction_net_earnings", period)
        head_applies_alone = benunit("council_tax_reduction_head_applies_alone", period)
        lone_parent = ~head_applies_alone & benunit("is_lone_parent", period)
        couple = ~head_applies_alone & benunit("is_couple", period)
        person = benunit.members
        applicant_or_partner = person(
            "is_council_tax_reduction_applicant_or_partner", period
        )
        disability = applicant_or_partner & person(
            "council_tax_reduction_pensioner_disability_earnings_condition", period
        )
        weekly_amount = select(
            [lone_parent, benunit.any(disability), couple],
            [national("lone_parent"), national("disability"), national("couple")],
            default=national("single"),
        )
        standard = min_(weekly_amount * WEEKS_IN_YEAR, net_earnings)
        # Para 10 in each: the additional earnings disregard.
        additional_amount = national("additional") * WEEKS_IN_YEAR
        # "Equal or exceed", compared in pence: net earnings are float32.
        covers_additional = np.round(net_earnings.astype(float), 2) >= np.round(
            (standard + additional_amount).astype(float), 2
        )
        hb_disregard = parameters(
            period
        ).gov.dwp.housing_benefit.means_test.income_disregard
        hours = remunerative_work_hours(benunit, period)
        works_at_least_16_hours = applicant_or_partner & (
            hours >= hb_disregard.worker_hours_lower
        )
        aged_worker = benunit.any(
            applicant_or_partner
            & (hours >= hb_disregard.worker_hours)
            & (person("age", period) >= hb_disregard.worker_age)
        )
        couple_with_child = couple & where(
            in_wales,
            benunit("council_tax_reduction_pensioner_family_premium", period) > 0,
            benunit(
                "is_responsible_for_child_or_young_person_for_council_tax_reduction",
                period,
            ),
        )
        family_worker = (lone_parent | couple_with_child) & benunit.any(
            works_at_least_16_hours
        )
        disabled_worker = benunit.any(disability & works_at_least_16_hours)
        wtc_worker = ~head_applies_alone & wtc_30_hour_element_applies(
            benunit, period, parameters, applicant_or_partner, couple
        )
        meets_conditions = aged_worker | family_worker | disabled_worker | wtc_worker
        additional = where(
            meets_conditions & covers_additional,
            additional_amount,
            0,
        )
        # The pensioner schedules apply to the schemes' pensioners: the
        # qualifying age for State Pension Credit, and no income-related
        # benefit or Universal Credit award (SI 2012/2885 reg 3; WSI
        # 2013/3029 reg 3; SSI 2012/319 reg 12).
        pensioner = benunit("council_tax_reduction_pensioner", period)
        in_great_britain = in_england | in_wales | in_scotland
        return where(pensioner & in_great_britain, standard + additional, 0)
