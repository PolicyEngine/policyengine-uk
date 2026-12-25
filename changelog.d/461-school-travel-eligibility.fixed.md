Loading a dataset now stops with a clear error if an input that is a list of values holds a position off its list, where -1 was read as the last value.

School travel checks now reject masked and wrapped values, complex numbers, time spans, extended precision numbers and timestamps even one nanosecond past midnight before they can change eligibility.
