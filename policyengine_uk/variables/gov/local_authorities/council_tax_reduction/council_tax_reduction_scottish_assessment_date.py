from policyengine_uk.model_api import *


class council_tax_reduction_scottish_assessment_date(Variable):
    value_type = date
    entity = BenUnit
    definition_period = YEAR
    label = "Scottish Council Tax Reduction assessment date"
    unit = "date"
    default_value = date(9999, 1, 1)
    documentation = (
        "Assessment date within the Scottish financial year beginning on 1 April "
        "of the model year. The Scottish family premiums, working-age child "
        "disability premiums, adult enhanced disability conditions and historic "
        "capital tariff threshold read their dated rules at this date. For a "
        "calendar-labelled model year the default is 30 April. Amounts remain "
        "annual equivalents of the weekly or monthly amounts."
    )
