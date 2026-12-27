"""Dropping the repeated value records of the fee table's parameters.

The UK model's fiscal-year conversion gives every leaf under ``gov`` one value
record a year from 2015 to 2041. A fee that changes once in that time then has
about 27 records, nearly all with the same value as the one before. Across the
table's 4,480 leaves (scale brackets included) that was 123,658 records, and
every simulation holds two copies of them (its system's parameters and its
baseline's), which made a household simulation with no firm in it hold about
70 MB more.

A parameter's value at a date is the value of its latest record that starts on
or before that date. A record whose value is the same as the record before it
therefore never changes a value at any date, and dropping it leaves every
value as it was. Code that reads a leaf's list of records to find the dates
its value changes, such as ``policyengine_uk.utils.excise.fiscal_year_segments``,
would see fewer dates on a node this has run on, and must not be pointed at
the fee table.
"""

from policyengine_core.parameters import Parameter


def _same(record, older) -> bool:
    return (
        type(record.value) is type(older.value)
        and record.value == older.value
        and record.metadata == older.metadata
    )


def drop_repeated_records(node) -> int:
    """Drop every value record under ``node`` that repeats the one before it.

    Each leaf below ``node``, the brackets of scales included, keeps its oldest
    record and every record whose value (or record metadata) differs from the
    record just before it. Returns the number of records dropped.
    """
    dropped = 0
    for leaf in node.get_descendants():
        if not isinstance(leaf, Parameter):
            continue
        # Newest first, as core keeps them.
        records = leaf.values_list
        kept = [
            record
            for record, older in zip(records, records[1:])
            if not _same(record, older)
        ]
        if records:
            kept.append(records[-1])
        # No parameter cache needs clearing: no value at any date changes.
        if len(kept) < len(records):
            dropped += len(records) - len(kept)
            leaf.values_list = kept
    return dropped
