"""Build a separate forecast index for each protected pension-age HB allowance.

Keep main's forecast identity: guarantee plus published maximum Savings
Credit (DWP A3/2021 paras 3–5). Published HB amounts include independent
rounding and remain exact. The maximum Savings Credit part is the maximum
parameter's own projection, so a reform to the maximum, from any year,
reaches the allowances, as it did when they were derived after general
uprating. Reformed allowance bases use their own retained component; a base
below its guarantee follows earnings without a retained component. A
guarantee reform moves the forecast allowances along its reformed uprated
path, as on main. These indices run before general uprating.
"""

from sys import float_info

from policyengine_core.parameters import Parameter, ParameterNode

from policyengine_uk.parameters.gov.dwp.pension_credit.savings_credit.create_savings_credit_threshold import (
    enacted_maximum,
    last_projected_year,
    preserve_zero_anchor,
    projected_maximum_values,
    uprated_values,
)
from policyengine_uk.parameters.gov.dwp.pension_credit.pension_age_projection_base import (
    projection_base_year,
)
from policyengine_uk.parameters.gov.economic_assumptions.create_statutory_uprating_inputs import (
    CPI_OBSERVATION_MONTH_DAY,
)


# Each protected allowance, with the standard minimum guarantee it holds.
ALLOWANCE_GUARANTEES = {"single": "SINGLE", "lone_parent": "SINGLE", "couple": "COUPLE"}


def base_instant(base_year: int) -> str:
    return f"{base_year}-04-01"


def project_retained_uplift(amount: float, cpi_growth: float) -> float:
    """Project the retained Savings Credit uplift without a cash reduction."""
    return amount * (1 + max(cpi_growth, 0))


def protected_allowance_index_values(
    base_allowance: float,
    guarantee_component: float,
    earnings_index: Parameter,
    cpi_september: Parameter,
    final_observation_year: int,
    *,
    base_year: int,
    retained_maximum: float | None = None,
    price_index: Parameter | None = None,
    maxima: dict[int, float] | None = None,
    guarantees: dict[int, float] | None = None,
) -> dict[str, float]:
    """Build a component-weighted index from the last enacted allowance.

    ``maxima`` gives the maximum Savings Credit in each forecast year, which
    then replaces the retained component. Without it, the retained component
    is projected by non-negative September CPI.
    ``guarantees`` gives the guarantee's reformed uprated path; without it,
    the own-base fallback projects the guarantee component by earnings.
    """
    retained_uplift = (
        base_allowance - guarantee_component
        if retained_maximum is None
        else retained_maximum
    )
    if base_allowance < guarantee_component or retained_uplift < 0:
        raise ValueError(
            "The protected Housing Benefit allowance cannot be lower than "
            "the corresponding Pension Credit guarantee."
        )
    start = base_instant(base_year)
    if base_allowance <= 0:
        # The index scales the base, so a reform's zero allowance stays zero.
        return {start: 1.0}

    base_earnings_index = float(earnings_index(start))
    values = {start: 1.0}
    for year in range(base_year + 1, final_observation_year + 2):
        observation_year = year - 1
        guarantee = (
            guarantees[year]
            if guarantees is not None
            else guarantee_component
            * (float(earnings_index(f"{year}-04-01")) / base_earnings_index)
        )
        growth = (
            float(price_index(f"{year}-04-01"))
            / float(price_index(f"{year - 1}-04-01"))
            - 1
            if price_index is not None
            else float(cpi_september(f"{observation_year}-{CPI_OBSERVATION_MONTH_DAY}"))
        )
        retained_uplift = (
            maxima[year]
            if maxima is not None
            else project_retained_uplift(retained_uplift, growth)
        )
        # Core divides by the index at later explicit anchors. A zero
        # guarantee and maximum must therefore leave a positive index.
        values[f"{year}-04-01"] = min(
            max((guarantee + retained_uplift) / base_allowance, float_info.min),
            float_info.max,
        )
    return values


def _projection_parameter(
    allowance: str,
    base_allowance: float,
    guarantee_component: float,
    earnings_index: Parameter,
    cpi_september: Parameter,
    final_observation_year: int,
    base_year: int,
    retained_maximum: float | None,
    price_index: Parameter,
    maxima: dict[int, float] | None = None,
    guarantees: dict[int, float] | None = None,
) -> Parameter:
    retained_uplift = (
        base_allowance - guarantee_component
        if retained_maximum is None
        else retained_maximum
    )
    relationship_label = allowance.replace("_", "-")
    fiscal_year = f"{base_year}-{(base_year + 1) % 100:02d}"
    guarantee_source = (
        "the reformed Pension Credit guarantee, as uprated from its last explicit value"
        if guarantees is not None
        else f"a £{guarantee_component:g} Pension Credit guarantee component"
    )
    savings_credit_component = (
        "the maximum Savings Credit, as uprated from its last explicit value. "
        "The guarantee component follows its reformed uprated path; "
        "the maximum follows non-negative September CPI."
        if maxima is not None
        else f"a £{retained_uplift:g} Savings Credit component. "
        "The components follow the shared statutory "
        "earnings index and non-negative September CPI, respectively."
    )
    return Parameter(
        (
            "gov.dwp.housing_benefit.allowances."
            f"protected_pension_age_uprating.{allowance}"
        ),
        data={
            "description": (
                f"Forecast index for the protected {relationship_label} "
                f"pension-age Housing Benefit allowance. The £{base_allowance:g} "
                f"{fiscal_year} base is retained exactly. Forecasts combine a "
                f"{guarantee_source} "
                f"and {savings_credit_component} "
                "Projected values are not enacted rates."
            ),
            "values": protected_allowance_index_values(
                base_allowance,
                guarantee_component,
                earnings_index,
                cpi_september,
                final_observation_year,
                base_year=base_year,
                retained_maximum=retained_maximum,
                price_index=price_index,
                maxima=maxima,
                guarantees=guarantees,
            ),
            "metadata": {
                "unit": "/1",
                "label": (
                    f"Protected {relationship_label} pension-age Housing "
                    "Benefit allowance forecast index"
                ),
                "reference": [
                    {
                        "title": (
                            "Social Security Administration Act 1992 section 150"
                        ),
                        "href": (
                            "https://www.legislation.gov.uk/ukpga/1992/5/section/150"
                        ),
                    },
                    {
                        "title": (
                            "Social Security Administration Act 1992 section 150A"
                        ),
                        "href": (
                            "https://www.legislation.gov.uk/ukpga/1992/5/section/150A"
                        ),
                    },
                    {
                        "title": (
                            "A14/2025 Housing Benefit uprating for the "
                            "financial year ending March 2027, paragraphs "
                            "5, 6 and 20"
                        ),
                        "href": (
                            "https://www.gov.uk/government/publications/"
                            "housing-benefit-adjudication-circulars-2025/"
                            "a142025-housing-benefit-uprating-for-the-"
                            "financial-year-ending-march-2027"
                        ),
                    },
                    {
                        "title": (
                            "ONS KAC3 average weekly earnings, whole economy, total pay"
                        ),
                        "href": (
                            "https://www.ons.gov.uk/"
                            "employmentandlabourmarket/peopleinwork/"
                            "earningsandworkinghours/timeseries/kac3/lms"
                        ),
                    },
                    {
                        "title": "ONS D7G7 Consumer Prices Index annual rate",
                        "href": (
                            "https://www.ons.gov.uk/economy/"
                            "inflationandpriceindices/timeseries/d7g7/mm23"
                        ),
                    },
                ],
            },
        },
    )


def _project_welsh_allowances_to_housing_benefit_base(
    parameters: ParameterNode, base_allowances: ParameterNode, base_year: int
) -> None:
    """Project Welsh rates up to the first date of the shared forecast index."""
    try:
        welsh = parameters.get_child(
            "gov.local_authorities.wales.council_tax_reduction.pensioners."
            "applicable_amount.personal_allowance"
        )
    except ValueError:
        # Partial parameter trees can contain only the shared programmes.
        return

    for allowance, shared in (
        (welsh.single_or_lone_parent, base_allowances.single.aged),
        (welsh.couple, base_allowances.couple.aged),
    ):
        last_date = allowance.values_list[0].instant_str
        if last_date >= base_instant(base_year):
            continue

        # Apply the growth in the shared allowance since the last Welsh rate.
        # From the shared base onwards, Core applies its forecast index.
        last_amount = float(allowance(last_date))
        last_shared_amount = float(shared(last_date))
        for year in range(int(last_date[:4]), base_year + 1):
            at = base_instant(year)
            if at > last_date:
                allowance.update(
                    start=at, value=last_amount * float(shared(at)) / last_shared_amount
                )


def project_pension_age_allowances(
    parameters: ParameterNode,
    unreformed: ParameterNode | None = None,
    enacted: ParameterNode | None = None,
) -> ParameterNode:
    """Add a protected-allowance forecast index for each allowance.

    Forecasts follow the reformed guarantee and maximum as general uprating
    projects them, retaining the enacted allowance as the index denominator.
    If its own allowance base changes, the index uses the reformed pair.
    A reformed allowance below its
    guarantee keeps no retained Savings Credit, so it is projected whole with
    the guarantee's earnings path, as an allowance equal to its guarantee is.
    The enacted pair is still validated, so a rates update that puts an
    allowance below its guarantee fails. Earnings and CPI inputs come from
    the reform's parameter tree.

    The maximum Savings Credit part is read from the reform's tree as general
    uprating will project it, so a reform to the maximum from the base year
    or any later year moves each allowance whose own base is unchanged. A
    reformed allowance base takes precedence: its own retained component is
    projected, as before.
    """
    allowances = parameters.gov.dwp.housing_benefit.allowances
    projection_base = (
        enacted
        if enacted is not None
        else (parameters if unreformed is None else unreformed)
    )
    base_year = projection_base_year(projection_base)
    start = base_instant(base_year)
    base_allowances = projection_base.gov.dwp.housing_benefit.allowances
    reformed_guarantees = (
        parameters.gov.dwp.pension_credit.guarantee_credit.minimum_guarantee
    )
    guarantees = (
        projection_base.gov.dwp.pension_credit.guarantee_credit.minimum_guarantee
    )
    earnings_index = parameters.gov.economic_assumptions.indices.earnings_uprating
    cpi_september = (
        parameters.gov.economic_assumptions.statutory_uprating_inputs.cpi_september
    )
    projection = ParameterNode(
        name=("gov.dwp.housing_benefit.allowances.protected_pension_age_uprating"),
        data={},
    )
    allowances.add_child("protected_pension_age_uprating", projection)

    final_observation_year = last_projected_year(parameters) - 1
    price_index = parameters.gov.economic_assumptions.indices.september_cpi_uprating
    for allowance_name, relationship in ALLOWANCE_GUARANTEES.items():
        allowance = float(getattr(base_allowances, allowance_name).aged(start))
        guarantee = float(getattr(guarantees, relationship)(start))
        allowance_parameter = getattr(allowances, allowance_name).aged
        reformed_allowance = float(allowance_parameter(start))
        if max(entry.instant_str for entry in allowance_parameter.values_list) < start:
            # Keep a pre-base reform's amount through the common base, where
            # its generated forecast index begins.
            allowance_parameter.update(start=start, value=reformed_allowance)
        retained_maximum = enacted_maximum(projection_base, relationship, base_year)
        maxima = projected_maximum_values(
            parameters, relationship, base_year, final_observation_year + 1
        )
        guarantee_path = uprated_values(
            getattr(reformed_guarantees, relationship),
            parameters,
            range(base_year + 1, final_observation_year + 2),
        )
        if reformed_allowance != allowance:
            retained_maximum = None
            maxima = None
            guarantee_path = None
            allowance = reformed_allowance
            guarantee = min(
                float(getattr(reformed_guarantees, relationship)(start)),
                reformed_allowance,
            )
        index = _projection_parameter(
            allowance_name,
            allowance,
            guarantee,
            earnings_index,
            cpi_september,
            final_observation_year,
            base_year,
            retained_maximum,
            price_index,
            maxima,
            guarantee_path,
        )
        projection.add_child(allowance_name, index)
        preserve_zero_anchor(allowance_parameter, index)
    _project_welsh_allowances_to_housing_benefit_base(
        parameters, base_allowances, base_year
    )
    return parameters
