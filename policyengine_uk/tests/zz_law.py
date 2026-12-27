"""A law sheet for student finance in England, worked from the true family.
SI 2011/1986 Sch 4 paras 1 to 7 and 9, regs 80A to 80C, 90 and 105. Amounts read
from the text in force on 1 August of each year."""
import math
Y = {
2016:([6904,10702,8200],[8.59,8.34,8.49],[8144,11671,9347],[5.384,5.743,5.496],(3469,5.46),[3039,5330,3821]),
2017:([7097,11002,8430],[8.36,8.12,8.26],[8372,11998,9609],[5.237,5.59,5.346],(3566,5.31),[3124,5479,3928]),
2018:([7324,11354,8700],[8.1,7.87,8.01],[8640,12382,9916],[5.075,5.418,5.185],(3680,5.15),[3224,5654,4054]),
2019:([7529,11672,8944],[7.88,7.66,7.79],[8882,12729,10194],[4.936,5.272,5.043],(3783,5.01),[3314,5812,4168]),
2020:([7747,12010,9203],[7.66,7.46,7.58],[9140,13098,10490],[4.797,5.13,4.903],(3893,4.87),[3410,5981,4289]),
2021:([7987,12382,9488],[7.43,7.24,7.36],[9423,13504,10815],[4.653,4.979,4.76],(4014,4.73),[3516,6166,4422]),
2022:([8171,12667,9706],[7.27,7.08,7.2],[9640,13815,11064],[4.551,4.867,4.654],(4106,4.63),[3597,6308,4524]),
2023:([8400,13022,9978],[7.08,6.89,7.01],[9910,14202,11374],[4.431,4.736,4.531],(4221,4.51),[3698,6485,4651]),
2024:([8610,13348,10227],[6.91,6.73,6.84],[10158,14557,11658],[4.323,4.624,4.42],(4327,4.4),[3790,6647,4767]),
2025:([8877,13762,10544],[6.71,6.53,6.64],[10473,15008,12019],[4.196,4.487,4.289],(4461,4.27),[3907,6853,4915]),
2026:([9118,14135,10830],[6.54,6.36,6.47],[10757,15415,12345],[4.088,4.37,4.179],(4582,4.16),[4013,7039,5048]),
}
def steps(excess, step):
    pence = round(excess * 100)
    return 0 if pence <= 0 else (pence * 10) // round(step * 1000)
def loan(year, age, cat, special, income):
    X, a, S, b, sixty, low = Y[year]
    if age >= 60:
        v = sixty[0] - steps(income - 25000, sixty[1]); return v if v >= 50 else 0
    if special:
        v = S[cat] - steps(min(income, 42875) - 25000, b[cat]) - steps(income - 42875, a[cat])
    else:
        v = X[cat] - steps(income - 25000, a[cat])
    return max(v, low[cat])
def step1(p):
    return sum(p.get(k, 0) for k in ("employment_income", "savings_interest_income", "self_employment_income", "dividend_income", "private_pension_income"))
def relief(p):
    c = p.get("personal_pension_contributions", 0)
    return min(c, max(3600, p.get("employment_income", 0) + p.get("self_employment_income", 0)))
def residual(p, own):
    if own: return max(0, step1(p) - p.get("employment_income", 0) - relief(p))
    return max(0, step1(p) - relief(p) - (1130 if p.get("in_HE") else 0))
def income(h):
    """h holds the truth: people, who the parents, partner and dependants are."""
    P = h["people"]; s = P[h["s"]]; t = h["truth"]
    total = residual(s, True) + sum(residual(P[i], False) for i in (t["partner"] if t["independent"] else t["parents"]))
    return max(0, total - 1130 * t["dependants"])
def travel(h):
    """Reg 104 and Sch 4 para 9: £303, and £1 for each complete step over £39,796."""
    return max(0, 2500 - 303 - steps(income(h) - 39796, 8.97 if h["year"] == 2016 else 8.73))
def law(h):
    s = h["people"][h["s"]]; t = h["truth"]
    cat = 0 if t["home"] else (1 if h["region"] == "LONDON" else 2)
    i = income(h)
    return i, loan(h["year"], s["age"], cat, bool(s.get("is_parent")), i)
