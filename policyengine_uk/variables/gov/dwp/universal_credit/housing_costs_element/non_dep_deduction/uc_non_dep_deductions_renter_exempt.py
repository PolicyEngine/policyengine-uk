from policyengine_uk.model_api import *


class uc_non_dep_deductions_renter_exempt(Variable):
    value_type = bool
    entity = BenUnit
    label = "Universal Credit renter exempt from all housing cost contributions"
    documentation = (
        "The model exempts the benefit unit from all housing cost contributions "
        "if any person flagged by is_uc_single_or_joint_claimant is blind or "
        "receives middle or highest rate Disability Living Allowance or Child "
        "Disability Payment care, the Personal Independence Payment or Adult "
        "Disability Payment daily living component, or an attendance "
        "payment that uc_receives_attendance_allowance recognises. That flag "
        "reads Attendance Allowance and Armed Forces Independence Payment. "
        "Separate inputs are absent for the other statutory heads, including "
        "qualifying disablement pension increases, civilian injury payments "
        "and war pension attendance additions. The "
        "claimant flag excludes a partner when the other person claims as a "
        "single person under regulation 3(3). The model represents Pension Age "
        "Disability Payment and Scottish Adult Disability Living Allowance "
        "through their legacy equivalents. The statutory exemption for qualifying "
        "payments suspended during a hospital stay sits outside this formula."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/15",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/1",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/14",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/1",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/2",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/3",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/2",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/3",
    )

    def formula(benunit, period, parameters):
        # Sch 4 para 1(2): "renters" are the claimants and "joint renters"
        # the joint claimants, so a partner whom reg 3(3) leaves out of the
        # claim is neither.
        person = benunit.members
        renter = person("is_uc_single_or_joint_claimant", period)
        qualifying = (
            person("is_blind", period)
            | person("dla_sc_middle_plus", period)
            # Para 15(2)(c) uses "attendance allowance" as reg 2 defines it.
            | person("uc_receives_attendance_allowance", period)
            | (person("pip_dl", period) > 0)
        )
        # Native Scottish awards are registered by the Scottish Budget model.
        variables = benunit.simulation.tax_benefit_system.variables
        if "adp_daily_living" in variables:
            qualifying = qualifying | (person("adp_daily_living", period) > 0)
        if "has_middle_or_higher_cdp_care_award" in variables:
            qualifying = qualifying | person(
                "has_middle_or_higher_cdp_care_award", period
            )
        return benunit.any(renter & qualifying)
