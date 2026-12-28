"""Law sheet for the check, by hand from SI 2011/1986 Sch 4, regs 80A-80C, 90."""
R = {  # year: ordinary max A,B,D; steps (thousandths); special max; steps; minima
2018: ((7324, 11354, 8700), (8100, 7870, 8010), (8640, 12382, 9916), (5075, 5418, 5185), (3224, 5654, 4054)),
2022: ((8171, 12667, 9706), (7270, 7080, 7200), (9640, 13815, 11064), (4551, 4867, 4654), (3597, 6308, 4524)),
2024: ((8610, 13348, 10227), (6910, 6730, 6840), (10158, 14557, 11658), (4323, 4624, 4420), (3790, 6647, 4767)),
2025: ((8877, 13762, 10544), (6710, 6530, 6640), (10473, 15008, 12019), (4196, 4487, 4289), (3907, 6853, 4915)),
2026: ((9118, 14135, 10830), (6540, 6360, 6470), (10757, 15415, 12345), (4088, 4370, 4179), (4013, 7039, 5048)),
}
def pence(x): return int(round(x * 100))
def whole(over_pence, step_thousandths): return max(0, over_pence) * 10 // step_thousandths
def loan(y, home, london, special, inc):
    c = 0 if home else 1 if london else 2; m, st, sm, sst, low = R[y]; i = pence(inc)
    if special: v = sm[c] - whole(min(i, 4287500) - 2500000, sst[c]) - whole(i - 4287500, st[c])
    else: v = m[c] - whole(i - 2500000, st[c])
    return max(v, low[c])
TAXED = ("employment_income", "self_employment_income", "savings_interest_income", "dividend_income", "private_pension_income")
def own(p):  # para 4: no pay for work in the course year
    pen = p.get("personal_pension_contributions", 0)
    return max(0, sum(p.get(k, 0) for k in TAXED) - p.get("employment_income", 0) - pen)
def other(p):  # paras 5-7
    earn = p.get("employment_income", 0) + p.get("self_employment_income", 0)
    pen = min(p.get("personal_pension_contributions", 0), max(3600, earn))
    return max(0, sum(p.get(k, 0) for k in TAXED) - pen - 1130 * bool(p.get("in_HE")))
def law(y, london, people, s):
    """people carry the truth: _r in par, partner, sib, own, none; _d dependent; student: _home, _indep, _else (parents elsewhere)."""
    st = people[s]; ind = st["_indep"]
    count = [p for p in people if p.get("_r") == ("partner" if ind else "par")]
    kids = sum(1 for p in people if p.get("_d") and p.get("_r") == ("own" if ind else "sib"))
    inc = max(0, own(st) + (0 if ind else st.get("_else", 0)) + sum(map(other, count)) - 1130 * kids)
    care = any(p.get("_r") == "own" and p.get("_d") for p in people)
    out = dict(inc=inc, loan=loan(y, st["_home"], london, care, inc))
    if st.get("travel_grant_eligible_expenses"): out["travel"] = max(0, st["travel_grant_eligible_expenses"] - 303 - whole(pence(inc) - 3979600, 8730))
    if care and y >= 2024:
        B = sum(other(p) for p in people if p.get("_r") == "partner") + sum(p.get("savings_interest_income", 0) for p in people if p.get("_r") == "own")
        base = 1963 if y == 2024 else 2024
        out["pla"] = base if B <= 14910 else max(0, base - (B - 14910) / 2)
        if not any(p.get("_r") == "partner" for p in people):
            out["ccg"] = .85 * sum(p.get("childcare_expenses", 0) for p in people if p.get("_r") == "own" and p["age"] < 15) if B <= 9727 and st.get("childcare_grant_full_time_student") else 0
    return out
