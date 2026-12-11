from policyengine_uk.model_api import *


# Core rejects NaN inputs. As for other unrecorded inputs, -1 marks a
# missing row, and so does any other negative value.
MISSING_BASELINE_DEBIT = -1


class cps_baseline_marriage_allowance_debit(Variable):
    value_type = float
    entity = Person
    label = "Statutory Marriage Allowance debit included in supplied allowances"
    definition_period = YEAR
    unit = GBP
    default_value = MISSING_BASELINE_DEBIT
    documentation = (
        "The baseline's own Personal Allowance before a statutory Marriage "
        "Allowance election less its personal_allowance after the election. "
        "Supply the debit from the same calculation that produced the supplied "
        "allowances total, with an explicit 0 where that calculation took no "
        "debit. If the source used different statutory transfer parameters, "
        "supply its relinquishment or transferable amount alongside the debit. "
        "The debit may exceed the relinquished amount by at most £0.0078125 "
        "plus float32 epsilon times the relinquished amount, which covers "
        "float32 rounding of a source allowance below £262,144. "
        "A supplied personal_allowance bypasses the debit formula for "
        "the whole array. Only the CPS full transfer reads this input, for "
        "covered spouses with a supplied allowances total. In an input "
        "DataFrame, a column of a registered, non-identifier input for a "
        "whole calendar year adds that year to the dataset, so supply the "
        "debit for the year of the allowances total it describes. Any "
        "negative value, including the default -1, marks a missing row."
    )
