"""Identifier matcher used by the UK geography carry.

Moved unchanged out of ``isa_income.py`` so that module can return to its
released form. Callers align rows across years and tables with it until the
dataset identity contract replaces them with exact alignment; that change
deletes this module.
"""

import numpy as np
import pandas as pd


def _str_id_key(val) -> str:
    if isinstance(val, (bytes, np.bytes_)):
        return val.decode("utf-8", errors="replace")
    return str(val)


def _norm_id_key(val):
    if isinstance(val, (bytes, np.bytes_)):
        val = val.decode("utf-8", errors="replace")
    if isinstance(val, str):
        s = val.strip()
        if s.isdigit():
            return int(s)
        try:
            f = float(s)
            if f.is_integer():
                return int(f)
        except ValueError:
            pass
        return s
    if isinstance(val, (int, np.integer)) and not isinstance(val, bool):
        return int(val)
    if isinstance(val, (float, np.floating)):
        return int(val) if float(val).is_integer() else float(val)
    return str(val).strip()


def _match_id_positions(
    source_ids, target_ids, *, many_to_one: bool = False
) -> np.ndarray:
    """Match target IDs against source IDs: exact first, then unmatched str, then unmatched norm.

    When ``many_to_one=True`` (e.g. matching person foreign keys to group IDs),
    multiple target entries may map to the same source row as long as the
    matched source key is unique among all source rows.
    """
    src_list = (
        list(source_ids)
        if isinstance(source_ids, (list, tuple))
        else np.asarray(source_ids).tolist()
    )
    tgt_list = (
        list(target_ids)
        if isinstance(target_ids, (list, tuple))
        else np.asarray(target_ids).tolist()
    )
    src_idx = pd.Index(src_list)
    positions = (
        src_idx.get_indexer(tgt_list).copy()
        if src_idx.is_unique
        else np.full(len(tgt_list), -1, dtype=int)
    )
    if not (positions < 0).any():
        return positions
    used_src = set(positions[positions >= 0].tolist())
    rem_src = (
        list(range(len(src_list)))
        if many_to_one
        else [i for i in range(len(src_list)) if i not in used_src]
    )
    rem_tgt = [j for j, p in enumerate(positions.tolist()) if p < 0]
    if rem_src and rem_tgt:
        src_str_by_key: dict[str, list[int]] = {}
        for i in rem_src:
            src_str_by_key.setdefault(_str_id_key(src_list[i]), []).append(i)
        tgt_raw_by_str: dict[str, set] = {}
        if not many_to_one:
            for j in rem_tgt:
                v = tgt_list[j]
                tgt_raw_by_str.setdefault(_str_id_key(v), set()).add(v)
        for j in rem_tgt:
            s_val = _str_id_key(tgt_list[j])
            cands = src_str_by_key.get(s_val)
            if not cands:
                continue
            if many_to_one:
                if len(cands) == 1:
                    positions[j] = cands[0]
                else:
                    unclaimed = [i for i in cands if i not in used_src]
                    if len(unclaimed) == 1:
                        positions[j] = unclaimed[0]
            elif len(cands) == 1 and len(tgt_raw_by_str.get(s_val, ())) == 1:
                positions[j] = cands[0]
    if not (positions < 0).any():
        return positions
    used_src = set(positions[positions >= 0].tolist())
    rem_src = (
        list(range(len(src_list)))
        if many_to_one
        else [i for i in range(len(src_list)) if i not in used_src]
    )
    rem_tgt = [j for j, p in enumerate(positions.tolist()) if p < 0]
    if rem_src and rem_tgt:
        src_norm_by_key: dict = {}
        for i in rem_src:
            src_norm_by_key.setdefault(_norm_id_key(src_list[i]), []).append(i)
        tgt_raw_by_norm: dict = {}
        if not many_to_one:
            for j in rem_tgt:
                v = tgt_list[j]
                tgt_raw_by_norm.setdefault(_norm_id_key(v), set()).add(v)
        for j in rem_tgt:
            n_val = _norm_id_key(tgt_list[j])
            cands = src_norm_by_key.get(n_val)
            if not cands:
                continue
            if many_to_one:
                if len(cands) == 1:
                    positions[j] = cands[0]
                else:
                    unclaimed = [i for i in cands if i not in used_src]
                    if len(unclaimed) == 1:
                        positions[j] = unclaimed[0]
            elif len(cands) == 1 and len(tgt_raw_by_norm.get(n_val, ())) == 1:
                positions[j] = cands[0]
    return positions
