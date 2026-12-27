"""Steps 1 and 2 shared by the R&D expenditure credit (CTA 2009 s.1042I to
s.1042K) and the Audio-Visual and Video Games Expenditure Credits (s.1179CC).
"""

from policyengine_core.model_api import max_, min_


def expenditure_credit_after_notional_tax(credit, tax, rate):
    """What is left of ``credit`` after it is set against ``tax`` (step 1),
    capped at the credit less notional tax on it at ``rate`` (step 2)."""
    after_step_1 = max_(credit - tax, 0)
    return min_(after_step_1, credit * (1 - rate))
