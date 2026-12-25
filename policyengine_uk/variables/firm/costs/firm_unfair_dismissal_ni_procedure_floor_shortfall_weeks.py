from policyengine_uk.model_api import *


class firm_unfair_dismissal_ni_procedure_floor_shortfall_weeks(Variable):
    value_type = float
    entity = Firm
    label = "Weeks of pay added to reach the Northern Ireland basic award floor"
    documentation = (
        "In Northern Ireland, a tribunal raises a basic award of less than "
        "four weeks' pay to four weeks' pay where the dismissal is unfair "
        "because the employer did not complete a statutory dismissal or "
        "disciplinary procedure (ER(NI)O 1996 arts 130A(1) and 154(1A)). "
        "Enter the weeks of pay needed to lift each such employee's award "
        "to four, summed over employees: an employee aged 30 with one year "
        "of service has an award of one week, so enter three. Measure the "
        "award after any reduction under art 156(1) or (2) and before the "
        "reductions in art 156(3A) and (4). Enter only awards the tribunal "
        "raised: it need not do so where that would be unjust to the "
        "employer (art 154(1B)). Do not enter dismissals for "
        "a protected reason, whose minimum award is already higher. Keep "
        "each employee's service in the "
        "firm_unfair_dismissal_service_years inputs. Used only for firms in "
        "Northern Ireland; Great Britain has no such floor. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "week"
    reference = "https://www.legislation.gov.uk/nisi/1996/1919/article/154"
