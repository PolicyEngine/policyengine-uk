"""Amounts entered for an earlier year that still apply."""


def latest_entered_amount(person, variable_name, period):
    """Each person's amount from the latest input before ``period``, or nil.

    Core carries that input forward by itself when a formula returns None. A
    formula that works out the variable for some people needs it for the
    others, so that one family's result does not depend on another's.
    """
    holder = person.get_holder(variable_name)
    branch_name = person.simulation.branch_name
    earlier = [
        entered
        for entered in holder.get_input_periods(branch_name)
        if entered.start < period.start
    ]
    if not earlier:
        return person.empty_array()
    latest = max(earlier, key=lambda entered: (entered.start, entered.stop))
    return holder.get_array(latest, branch_name)
