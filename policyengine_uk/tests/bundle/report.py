import collections

TOL = 0.05
for reform in dict.fromkeys(r for r, *_ in PLAN["runs"]):
    got = {v: x for (r, v), x in results.items() if r == reform and x is not None}
    if not {"base", "joint"} <= set(got):
        continue
    base, joint = got["base"], got["joint"]
    alone = {v[5:]: x for v, x in got.items() if v.startswith("only:") and "+" not in v}
    without = {v[4:]: x for v, x in got.items() if v.startswith("but:")}
    keys = [k for k in joint if k in base]
    bad = [k for k in joint if not np.isfinite(joint[k]).all()]
    if bad:
        lines.append(f"{reform} NOT FINITE joint: {bad[:12]}")
    badb = [k for k in keys if not np.isfinite(base[k]).all()]
    if badb:
        lines.append(f"{reform} not finite on the base: {badb[:12]}")
    homes = {(k.split('|')[0], i) for k in keys for i in np.flatnonzero(np.abs(joint[k] - base[k]) > TOL)}
    n = sum(len(joint[k]) for k in keys if k.endswith("|household_net_income"))
    lines.append(f"{reform}: {n} homes, {len(homes)} differ between base and joined")
    for c, x in alone.items():
        hit, names = set(), collections.Counter()
        for k in keys:
            if k in x:
                w = np.flatnonzero(np.abs(x[k] - base[k]) > TOL)
                hit |= {(k.split('|')[0], i) for i in w}
                if len(w):
                    names[k.split('|')[1]] += len(w)
        lines.append(f"{reform} {c}: {len(hit)} homes; " + ", ".join(f"{a} {b}" for a, b in names.most_common(7)))
    if len(alone) < 5:
        continue
    # what single effects do not add up to
    odd = collections.defaultdict(dict)
    for k in keys:
        single = sum(np.nan_to_num(x[k] - base[k]) for x in alone.values() if k in x)
        rest = np.nan_to_num(joint[k] - base[k]) - single
        for i in np.flatnonzero(np.abs(rest) > max(TOL, 0.05)):
            year, name = k.split("|")
            movers = {c: float(x[k][i] - base[k][i]) for c, x in alone.items() if k in x and abs(x[k][i] - base[k][i]) > TOL}
            odd[year, int(i)][name] = (float(base[k][i]), float(joint[k][i]), movers)
    touch = collections.defaultdict(set)
    for c, x in alone.items():
        for k in keys:
            if k in x:
                for i in np.flatnonzero(np.abs(x[k] - base[k]) > TOL):
                    touch[k.split("|")[0], int(i)].add(c)
    groups = collections.defaultdict(list)
    for h, names in odd.items():
        movers = tuple(sorted({c for _, _, m in names.values() for c in m}))
        groups[movers].append((h, names))
    lines.append(f"{reform}: single effects do not add up in {len(odd)} homes, by the changes that move an odd figure alone:")
    for movers, hs in sorted(groups.items(), key=lambda x: -len(x[1])):
        for q, (h, names) in enumerate(hs[:3]):
            first = "; ".join(f"{a} {b:.0f}->{j:.2f} " + ",".join(f"{c}:{v:+.2f}" for c, v in m.items()) for a, (b, j, m) in sorted(names.items(), key=lambda q: PLAN['order'].index(q[0]) if q[0] in PLAN['order'] else 99)[:5])
            lines.append(f"  {'+'.join(movers) or 'none'}: {len(hs)} homes, no {q + 1}: {h[0]} no {h[1]}: {first} [{','.join(sorted(touch[h] - set(movers)))}]")
