from policyengine_uk.model_api import *


class is_full_time_student_for_council_tax_reduction(Variable):
    value_type = bool
    entity = Person
    label = "Full-time student under the Council Tax Reduction scheme"
    documentation = (
        "Whether this person attends or undertakes a qualifying full-time "
        "course of study under the local working-age Council Tax Reduction "
        "scheme. Supply this status when the course meets the scheme's "
        "student definition."
    )
    definition_period = YEAR
    set_input = set_input_dispatch_by_period
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/part/11/made",
        "https://www.kingston.gov.uk/sites/default/files/2026-07/Council%20Tax%20Reduction%20Scheme%202026-27.pdf",
        "https://www.merton.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%20L%20B%20Merton%202026-27.pdf",
        "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27",
        "https://www.westminster.gov.uk/sites/default/files/media/documents/council-tax-support-scheme-for-2026-27.pdf",
    )
