from collections import Counter
import pytest
from zz_homes import by_hand, homes
from zz_trees import run_trees

COUNT = 1320


def test_homes(tmp_path):
    r = run_trees("zz_homes.py", tmp_path, args=(str(COUNT),))
    lines = [f"stops {k} {v['stops']}" for k, v in r.items()]
    far, off, big = [], [], {}
    count = {k: Counter() for k in ("head", "new")}
    kinds, nation = Counter(), Counter()
    s = lambda v: [round(x, 2) for x in v]
    for h in homes(COUNT):
        got = {k: v["homes"][h["n"]] for k, v in r.items()}
        if None in got.values(): count["new"]["stopped"] += 1; continue
        law, cuts, tags = by_hand(h, r["new"]["scales"])
        gap = {k: max(abs(a - b) for a, b in zip(v[0], law)) for k, v in got.items()}
        tot = {k: abs(sum(v[0]) - sum(law)) for k, v in got.items()}
        who = " ".join(f"{x['f']}{x['role'][0]}{x['age']}{'o' if x.get('occupier') else ''}{'s' if x.get('spouse') else ''}{'U' if x.get('student') else ''}{'T' if x.get('training') else ''}{'D' if x.get('disregard') else ''}/{x['pay']}" for x in h["rows"])
        text = f"{h['n']} {h['spec'][0]} {h['spec'][1][:7]} {h['how']} bill {h['bill']} m{s(got['main'][0])} h{s(got['head'][0])} n{s(got['new'][0])} law{s(law)} {[(x['kind'][:4], x['lives'][0], 'old' * x['old'], 'no' * (not x['claims']), 'blind' * x['blind'], 'rent' * x['rent']) for x in h['fams']]} {who} {tags}".replace("'", "")
        for k in ("head", "new"):
            way = "nearer" if gap[k] < gap["main"] - 0.03 else "further" if gap[k] > gap["main"] + 0.03 else "equal"
            count[k][way] += 1; count[k]["total " + ("nearer" if tot[k] < tot["main"] - 0.03 else "further" if tot[k] > tot["main"] + 0.03 else "equal")] += 1
            d = abs(gap[k] - gap["main"])
            if d > big.get((k, way), (0, ""))[0]: big[k, way] = d, text
            if k == "new":
                nation[h["spec"][2], way] += 1
                if way == "further" or tot[k] > tot["main"] + 0.03: far.append(f"FURTHER {gap['main']:.2f}>{gap[k]:.2f} total {tot['main']:.2f}>{tot[k]:.2f} " + text)
                elif gap[k] > 0.03: off.append(f"OFF {gap['main']:.2f}>{gap[k]:.2f} " + text)
                if gap[k] > 0.03: kinds[str(tags)] += 1
        count["new"]["hb moved"] += any(abs(a - b) > 0.01 for a, b in zip(got["main"][1], got["new"][1]))
        for k in got: count["new"][f"off the sum: {k}"] += gap[k] > 0.03
    lines += [f"{k} {dict(v)}" for k, v in count.items()] + [str(dict(nation)), f"still off by kind {dict(kinds)}", f"further {len(far)} off {len(off)}"]
    lines += [f"BIG {k} {v[0]:.2f} {v[1]}" for k, v in big.items() if k[0] == "new"]
    pytest.fail("\n".join(lines + far[:25] + off[:25]), pytrace=False)
