import numpy as np
from policyengine_core.periods import DAY

from policyengine_uk.utils.parameters import uk_fiscal_year_period


def child_benefit_charge_share(
    income: np.ndarray, phase_out_start: float, phase_out_end: float
) -> np.ndarray:
    """Bound the charge share, treating nonpositive taper widths as a cliff."""
    income = np.asarray(income)
    width = phase_out_end - phase_out_start
    share = np.divide(
        np.maximum(income - phase_out_start, 0),
        width,
        out=np.asarray(income > phase_out_start, dtype=float),
        where=width > 0,
    )
    return np.clip(share, 0, 1)


def child_benefit_charge_percentage(
    income: np.ndarray, phase_out_start: float, phase_out_end: float
) -> np.ndarray:
    """The appropriate percentage of ITEPA 2003 s. 681C(2), as a fraction.

    One percentage point per hundredth of the phase-out band crossed (per £200
    from 2024-25), capped at 100 and rounded down to a whole number
    (s. 681C(3)(b)). Worked in float64, multiplying before dividing. With
    whole-pound band edges, an income on an exact step (exact in float32 too,
    below £16.7m) gives an integer-valued quotient, which IEEE division returns
    exactly, so no slack is added: slack would round a penny income just
    below a step up to it. A nonpositive band width is a cliff (100 points
    above the start).
    """
    income = np.asarray(income, dtype=np.float64)
    width = float(phase_out_end) - float(phase_out_start)
    excess = np.maximum(income - float(phase_out_start), 0)
    if width > 0:
        points = np.minimum(excess * 100 / width, 100)
    else:
        points = np.where(income > float(phase_out_start), 100.0, 0.0)
    return np.floor(points) / 100


def round_down_to_pounds(amount: np.ndarray) -> np.ndarray:
    """ITEPA 2003 s. 681C(3)(a): amounts not a whole number of pounds are
    rounded down. The amount is first taken to the nearest penny in float64,
    so that £4,199 stored as 4,198.9995 is not rounded down to £4,198, then
    to whole pounds by integer division of the pence. Child Benefit totals and
    charges are whole pence (weekly rates in pence, and whole percentage
    points of whole pounds), so the penny step loses nothing."""
    pence = np.round(np.asarray(amount, dtype=np.float64) * 100)
    return np.floor_divide(pence, 100)


def weekly_child_benefit_in_charge(person, period, income):
    """Assign each Monday's paid amounts under ITEPA 2003 s. 681B(3)–(4)."""
    simulation = person.simulation
    fiscal_year = uk_fiscal_year_period(period.start.year)
    weeks = sorted(
        week
        for week in simulation.get_known_periods("child_benefit_paid_in_week")
        if week.unit == DAY
        and week.size == 1
        and fiscal_year.start <= week.start <= fiscal_year.stop
        and week.start.date.weekday() == 0
    )
    total_pence = np.zeros(person.count, dtype=np.int64)
    has_weekly_amount = person.filled_array(False)
    if not weeks or not person.count:
        return total_pence, has_weekly_amount

    ids = np.asarray(person.ids, dtype=str)
    sort_order = np.argsort(ids)
    sorted_ids = ids[sort_order]
    row = np.arange(person.count)
    axis_suffix = None
    if simulation.has_axes:
        # Core appends the cell index to each situation ID when it expands axes.
        people_per_cell = getattr(simulation, "_situation_people_per_axis_cell", None)
        if people_per_cell is None:
            people_per_cell = len(simulation.situation_input[person.entity.plural])
        axis_suffix = (row // people_per_cell).astype(str)

    for week in weeks:
        paid = simulation.get_array("child_benefit_paid_in_week", week)
        if paid is None:
            continue
        has_weekly_amount |= paid >= 0
        pence = np.rint(np.maximum(paid.astype(np.float64), 0) * 100).astype(np.int64)

        partner_id = simulation.get_array("child_benefit_partner_id_in_week", week)
        if partner_id is None:
            total_pence += pence
            continue

        if axis_suffix is not None:
            partner_id = np.where(
                partner_id != "", np.char.add(partner_id.astype(str), axis_suffix), ""
            )
        index = np.minimum(np.searchsorted(sorted_ids, partner_id), person.count - 1)
        known_partner = sorted_ids[index] == partner_id
        if np.any((paid > 0) & (partner_id != "") & ~known_partner):
            raise ValueError(
                "A weekly Child Benefit partner ID is absent from the population."
            )
        partner = sort_order[index]
        higher_income_partner = known_partner & (income[partner] > income)
        np.add.at(total_pence, np.where(higher_income_partner, partner, row), pence)

    return total_pence / 100, person.benunit.any(has_weekly_amount)
