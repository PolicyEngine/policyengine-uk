from policyengine_uk.model_api import *


class is_child_parental_leave_is_for(Variable):
    value_type = bool
    entity = Person
    label = "child whose birth or adoption caused a parent's leave"
    documentation = (
        "Whether a parent's current parental leave was started because of "
        "this child's birth or adoption. The parent then gets no working "
        "parent hours for this child on the strength of the leave (SI "
        "2022/1134 reg 16(3)(b); SI 2016/1257 reg 8(4), for adoption only, "
        "before December 2022), "
        "though other children keep theirs. The law makes an exception for a "
        "short time before the return to work, which the model leaves out. "
        "Unless set, a child under 1 is taken to be the one, but not a "
        "foster child with agreed outside work. Set it to false "
        "if the leave is for sickness, and to true "
        "for an older child, such as one just adopted. Setting it for one "
        "person gives everyone else false."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/16",
        "https://www.legislation.gov.uk/uksi/2016/1257/regulation/8/made",
    )

    def formula(person, period, parameters):
        # Being placed with a foster parent is neither birth nor adoption.
        agreed = person("is_looked_after_child", period) & person(
            "foster_child_work_agreed_for_free_hours", period
        )
        return (person("age", period) < 1) & ~agreed
