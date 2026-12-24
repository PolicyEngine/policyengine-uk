import numpy as np
from policyengine_core.periods import period as to_period
from policyengine_uk.tests.test_council_tax_reduction_hospital_applicant import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age import _applicant as A
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import is_scotland_scheme


def test_debug():
    couples = draw_couples(2026)
    out = []
    for sub in (couples, [couples[238]], couples[230:240]):
        i = len(sub) == 400 and 238 or (8 if len(sub) == 10 else 0)
        s = simulate(sub, 2026)
        b = s.populations["benunit"]
        p = to_period(2026)
        m = b.members
        c = m.household("country", p)
        out.append(
            dict(
                n=len(sub), i=i,
                liable=np.asarray(s.calculate("council_tax_reduction_liable_person", 2026))[2 * i : 2 * i + 2],
                pip=np.asarray(m(PIP_OR_SCOTTISH, p))[2 * i : 2 * i + 2],
                sc=np.asarray(is_scotland_scheme(c)).reshape(-1)[2 * i : 2 * i + 2],
                typ=str(type(c)),
                possible=np.asarray(A.possible_applicants(b, p))[2 * i : 2 * i + 2],
                awp=np.asarray(A.applicants_with_hospital_premium(b, p))[2 * i : 2 * i + 2],
                lcw=np.asarray(s.calculate("council_tax_reduction_applicant_has_limited_capability_for_work", 2026))[i],
                dev=np.asarray(s.calculate("council_tax_reduction_devolved_working_age", 2026))[i],
                uc=np.asarray(s.calculate("council_tax_reduction_working_age_has_universal_credit", 2026))[i],
                prem=has_disability_premium(s, 2026)[i],
                nliable=int(np.asarray(s.calculate("council_tax_reduction_liable_person", 2026)).sum()),
            )
        )
    raise ValueError("\n".join(map(str, out)))
