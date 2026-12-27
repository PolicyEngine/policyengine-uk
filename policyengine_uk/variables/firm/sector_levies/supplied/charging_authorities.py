from policyengine_uk.model_api import *


class firm_cil_paid(Variable):
    value_type = float
    entity = Firm
    label = "Community Infrastructure Levy (council CIL)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the Community "
        "Infrastructure Levy the firm paid to councils in England on its "
        "new development: the local rate per square metre in each council's "
        "charging schedule times the net additional floorspace times the "
        "RICS CIL index ratio (CIL Regulations 2010 Sch 1), plus any late "
        "commencement surcharge. Not the Mayoral CIL. A term of "
        "firm_statutory_levies through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/guidance/community-infrastructure-levy"


class firm_building_safety_levy_paid(Variable):
    value_type = float
    entity = Firm
    label = "Building safety levy (England)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the building "
        "safety levy charged to the firm as the named client (Building "
        "Safety Levy (England) Regulations 2025 reg 22) in levy liability "
        "notices given in the year, on building work for new residential "
        "buildings in England, from 1 October 2026 (reg 1(2); Building "
        "Safety Act 2022 s.58). Each building's levy is its chargeable "
        "floorspace times the applicable area rate of the council where it "
        "is, at a lower rate on a previously developed site (regs 16, 20 "
        "and 21, Sch 3). Each council has its own two rates, so the model "
        "holds no rate and a supplied rate would be the answer, not an "
        "input. A term of firm_statutory_levies through the fee table, not "
        "of firm_tax or firm_only_tax. Supply nothing for years before "
        "2026-27. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2022/30/section/58",
        "https://www.legislation.gov.uk/uksi/2025/1236/regulation/1",
        "https://www.legislation.gov.uk/uksi/2025/1236/regulation/16",
        "https://www.legislation.gov.uk/uksi/2025/1236/regulation/20",
        "https://www.legislation.gov.uk/uksi/2025/1236/regulation/22",
    )
