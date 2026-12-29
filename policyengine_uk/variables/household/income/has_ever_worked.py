from policyengine_uk.model_api import *


class has_ever_worked(Variable):
    value_type = bool
    entity = Person
    label = "Has ever worked"
    documentation = (
        "Whether the person has a recorded occupation (soc2020_major_group is "
        "not NONE) or is in work now (in_work: some hours, or some employment "
        "or self-employment income, in the year). "
        "NONE means none or unknown, so false means no work is recorded, not "
        "that the person has certainly never worked. "
        "A person described without an occupation gets true if they are in "
        "work in the year and false otherwise, so a retired or unemployed "
        "person reads false unless soc2020_major_group, or this variable, is "
        "supplied. employment_status is not read. "
        "The Family Resources Survey, the source of soc2020_major_group, asks "
        "people who are not in work whether they have ever had paid work and "
        "tells them to leave out casual and holiday work, so someone whose "
        "only past work was of that kind reads false; casual work in the year "
        "itself counts through in_work."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="DWP, Family Resources Survey 2024-25 question instructions (Ever Worked, EverWrk, p. 178; PDF p. 179)",
            href="https://doc.ukdataservice.ac.uk/doc/9563/mrdoc/pdf/9563_frs_2024-25_question_instructions_final.pdf",
        ),
    ]

    def formula(person, period, parameters):
        occupation = person("soc2020_major_group", period)
        has_occupation = occupation != occupation.possible_values.NONE
        return has_occupation | person("in_work", period)
