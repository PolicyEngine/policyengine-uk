from policyengine_uk.model_api import *
from policyengine_uk.utils.category_d_state_pension import assessed_category_d_mode
from policyengine_uk.utils.parameters import uk_fiscal_year_period
from policyengine_uk.utils.state_pension import COMPONENTS


class state_pension_deferral_increase(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    label = "State Pension deferral increase"
    documentation = (
        "Annualised increase at claim for qualifying deferral of a new or "
        "Category A/B State Pension. Excludes lump sums and assessed Category D."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/2014/19/section/17",
        "https://www.legislation.gov.uk/uksi/2015/173/regulation/10",
        "https://www.legislation.gov.uk/ukpga/1992/4/schedule/5",
        "https://www.legislation.gov.uk/uksi/1979/642/regulation/4",
    )

    def formula(person, period, parameters):
        weeks = max_(0, person("state_pension_weeks_deferred", period))
        if not np.any(weeks):
            return 0

        pension_type = person("state_pension_type", period)
        types = pension_type.possible_values
        deferral = parameters.gov.dwp.state_pension.deferral
        start = str(uk_fiscal_year_period(period.start.year).start)
        # Before a pension's first rate, no number of weeks brings an increase.
        new_weeks_per_percent = deferral.new_weeks_per_percent(start) or np.inf
        basic_weeks_per_percent = deferral.basic_weeks_per_percent(start) or np.inf
        annual = add(person, period, COMPONENTS)
        pence = np.rint(max_(annual, 0).astype(float) * 100 / WEEKS_IN_YEAR)

        # New pension: test the unrounded percentage before rounding the award.
        # Rounding the weekly increase to the nearest penny is a modelling choice.
        new = where(
            weeks >= new_weeks_per_percent,
            np.floor(pence * weeks / (100 * new_weeks_per_percent) + 0.5),
            0,
        )
        # Sundays do not count. Each week supplies one six-day increment.
        # Schedule 5 para 2(4) rounds each increment before aggregation.
        increment = np.floor(pence / (100 * basic_weeks_per_percent) + 0.5)
        total = weeks * increment
        basic = where(total * 100 >= pence, total, 0)
        weekly = select(
            [pension_type == types.NEW, pension_type == types.BASIC],
            [new, basic],
            default=0,
        )
        return where(
            assessed_category_d_mode(person, period), 0, weekly * WEEKS_IN_YEAR / 100
        )
