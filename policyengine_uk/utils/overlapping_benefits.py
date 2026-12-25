"""Benefits that overlap with one another, from their annual amounts."""

from policyengine_uk.model_api import *


def amounts_above_nil(person, period, benefits):
    """The amount each person has of each benefit, counted from nil up, so a
    negative input for one doesn't offset another. A list can name a family's
    or a household's benefit: each member then has the whole of it."""
    amounts = {}
    for benefit in benefits:
        entity = person.entity.get_variable(benefit, check_existence=True).entity
        holder = person if entity.is_person else getattr(person, entity.key)
        amounts[benefit] = max_(holder(benefit, period), 0)
    return amounts
