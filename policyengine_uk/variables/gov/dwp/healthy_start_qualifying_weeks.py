from policyengine_uk.model_api import *


class healthy_start_qualifying_weeks(Variable):
    label = "Qualifying weeks for Healthy Start"
    documentation = (
        "Annualised weeks for which the person qualifies for Healthy Start food. "
        "The model holds age, pregnancy and benefit-unit circumstances at "
        "assessment. It uses one twelfth of annual Universal Credit earnings "
        "for the assessment-period test and accounts for route opening dates and the "
        "income-related ESA closure. Benefit-unit membership proxies responsibility."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = "week"
    reference = (
        "https://www.legislation.gov.uk/uksi/2005/3262/regulation/3",
        "https://www.legislation.gov.uk/nisr/2006/478/regulation/4",
    )

    def formula_2015(person, period, parameters):
        dwp = parameters(period).gov.dwp
        p = dwp.healthy_start
        age = person("age", period)
        child = (age >= 0) & (age < p.child_age_limit)
        pregnant = (
            person("healthy_start_pregnancy_weeks", period) > p.pregnancy_week_threshold
        )
        country = person.household("country", period)
        ni = country == country.possible_values.NORTHERN_IRELAND
        covered = (
            ni
            | (country == country.possible_values.ENGLAND)
            | (country == country.possible_values.WALES)
        )
        if not np.any(covered & (child | pregnant)):
            return person.empty_array()

        young = age < p.young_pregnancy_age_limit
        adult_pregnancy = pregnant & ~young
        young_pregnancy = (
            pregnant
            & young
            & ~person("healthy_start_pregnancy_immigration_excluded", period)
        )
        benunit = person.benunit

        # The Child Tax Credit test uses relevant income before any passport
        # lifts the tax credit means test.
        no_ordinary_wtc = person.filled_array(True)
        ctc = person.filled_array(False)
        if dwp.tax_credits.active:
            no_ordinary_wtc = (benunit("working_tax_credit", period) <= 0) | benunit(
                "working_tax_credit_run_on", period
            )
            ctc = (
                (benunit("child_tax_credit", period) > 0)
                & (
                    benunit("tax_credits_current_year_income", period)
                    <= p.ctc_income_limit
                )
                & no_ordinary_wtc
            )
        income_support = (
            benunit("income_support", period) > 0
        ) & dwp.income_support.active
        jsa = (
            benunit("claimant_or_partner_jsa_income", period) > 0
        ) & dwp.JSA.income.active
        legacy = income_support | jsa | ctc
        share = (
            young_pregnancy
            | (adult_pregnancy & legacy)
            | (child & legacy & no_ordinary_wtc)
        )

        if np.any(covered & adult_pregnancy & ~share):
            esa = benunit("claimant_or_partner_esa_income", period) > 0
            couple = person("is_claimant_or_partner", period)
            esa_share = benunit.max(
                where(couple, person("esa_income_payable_share", period), 0)
            )
            share = max_(share, adult_pregnancy * esa * esa_share)

        candidates = child | adult_pregnancy
        uc_share = where(ni, p.uc_northern_ireland, p.uc_england_wales)
        if np.any(covered & candidates & (share < uc_share)):
            uc = (benunit("universal_credit", period) > 0) & (
                benunit("uc_earned_income_before_work_allowance", period)
                <= MONTHS_IN_YEAR * p.uc_earnings_limit
            )
            uc_dependent = person(
                "is_child_or_qualifying_young_person_for_universal_credit", period
            )
            uc_person = (candidates & uc_dependent) | (
                adult_pregnancy & person("is_uc_assessed_claimant", period)
            )
            share = max_(share, uc_share * uc * uc_person)

        pc_share = where(ni, p.pc_northern_ireland, p.pc_england_wales)
        if np.any(covered & candidates & (share < pc_share)):
            pc = benunit("pension_credit", period) > 0
            pc_dependent = person(
                "is_child_or_qualifying_young_person_for_pension_credit", period
            )
            pc_child_addition = benunit("child_minimum_guarantee_addition", period) > 0
            pc_person = (candidates & pc_dependent & pc_child_addition) | (
                adult_pregnancy & person("is_claimant_or_partner", period)
            )
            share = max_(share, pc_share * pc * pc_person)

        return WEEKS_IN_YEAR * covered * share
