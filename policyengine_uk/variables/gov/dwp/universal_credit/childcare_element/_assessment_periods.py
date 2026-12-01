"""Assessment-period records contributing to an annual childcare calculation."""


def assessment_periods_with_childcare_inputs(benunit, year):
    simulation = benunit.simulation
    holder = simulation.get_holder("uc_childcare_assessment_period_expenses")
    start = year.start.offset(3, "month")
    stop = start.offset(12, "month")
    return sorted(
        month
        for month in holder.get_input_periods(simulation.branch_name)
        if start <= month.start < stop
    )
