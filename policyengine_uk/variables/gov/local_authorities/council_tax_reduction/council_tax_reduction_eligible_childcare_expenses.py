from policyengine_uk.model_api import *


class council_tax_reduction_eligible_childcare_expenses(Variable):
    value_type = float
    entity = Person
    label = "Childcare spending that a London Council Tax Reduction scheme counts"
    documentation = (
        "The part of this person's childcare_expenses for the year that "
        "Merton, Newham or Kingston upon Thames counts as relevant childcare "
        "charges for working-age Council Tax Reduction, and never more than "
        "those. Enter it for a child around the age limit: the schemes allow "
        "care until the first Monday in September after a child's fifteenth "
        "birthday, or the sixteenth for a disabled child. Enter 0 if all the "
        "care came after that Monday, and the care before it otherwise, "
        "whatever the child's age on 6 October. It can also leave out care of "
        "a kind the schemes do not allow, or care before a partner's 196 days "
        "of limited capability for work were up. For two or more children "
        "record spending and any eligible part on each child. A parent total "
        "alone gets the one-child cap. In Merton in 2026-27 a lone parent "
        "earning £34,000 at 35 hours with children aged three and five, a "
        "£2,000 bill and no Universal Credit gets £1,479.54 for £15,600 "
        "on the parent (£9,100 cap), or £2,000 for £7,800 on each child "
        "(£15,600 cap). Where the spending is "
        "recorded on a parent, enter this on the parent: without it, a "
        "parent's own record counts for nothing in the income calculation "
        "where a child may be past the cut-off, whatever is entered for the "
        "child. childcare_expenses stays at everything the family spends, as "
        "Universal Credit, Tax-Free Childcare and other benefits read that. "
        "Nothing else reads this one. Any negative value, including the "
        "default -1, means that it was not entered. The income calculation "
        "then takes all of childcare_expenses for a child whose care "
        "qualifies all year. This includes a child whose supplied date_of_birth "
        "puts the September cut-off after the tax year. Otherwise, at age 15 "
        "or above (16 if disabled), enter the eligible part explicitly."
    )
    definition_period = YEAR
    unit = GBP
    default_value = -1
    reference = (
        "https://www.merton.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%20L%20B%20Merton%202026-27.pdf",
        "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026",
        "https://www.kingston.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%202026%20-%202027.pdf",
    )
