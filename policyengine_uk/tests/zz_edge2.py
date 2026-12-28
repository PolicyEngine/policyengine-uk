from zz_edge_base import *

SOLO = lambda **k: k
LET = lambda r, c: dict(property_income=r, property_rental_income=r, property_finance_costs=c)
# A landlord with a pension and a spouse, one of whom has only a gross gift supplied.
gross = [[{W: w, G: 0, "gift_aid_grossed_up": g, **LET(3000, 2000)}, {W: 12000, G: 1, "gift_aid_grossed_up": 1.25}] for w in (9500, 11500, 12300) for g in (0, 700, 3000, 9000)]
case("landlord gross beside a donor", lambda l: show(l, sim(gross)))
gross_spouse = [[{W: w, G: 5, "gift_aid_grossed_up": 6.25, **LET(3000, 2000)}, {W: 13000, G: 0, "gift_aid_grossed_up": g}] for w in (9500, 11500, 12300) for g in (0, 700, 3000, 9000)]
case("landlord, spouse gross", lambda l: show(l, sim(gross_spouse)))
own = [[{W: w, G: g, **LET(r, c)}, {W: s, G: h}] for w, r, c in ((11000, 3000, 2600), (12300, 1400, 1300), (10500, 5000, 3900), (20000, 1800, 900)) for g, s, h in ((300, 13800, 0), (900, 9000, 60), (0, 13500, 700), (2400, 0, 0))]
case("landlords", lambda l: show(l, sim(own)))
case("landlords abolish", lambda l: show(l, sim(own, Abolish)))
case("landlords neutral", lambda l: show(l, sim(own, Neutral)))
case("landlords gross neutral", lambda l: show(l, sim(own, NeutralGross)))
CPS = "gov.contrib.cps.marriage_tax_reforms"
ALL = f"{Y}-01-01.{Y + 1}-12-31"
for label, reform in {
    "full transfer": {f"{CPS}.expanded_ma.ma_rate": {ALL: 1.0}, f"{CPS}.expanded_ma.remove_income_condition": {ALL: True}},
    "split": {f"{CPS}.marriage_neutral_it.neutralise_income_tax": {ALL: True}},
    "split children": {f"{CPS}.marriage_neutral_it.neutralise_income_tax": {ALL: True}, f"{CPS}.marriage_neutral_it.max_child_age": {ALL: 5}},
    "rate 1 off": {"gov.hmrc.income_tax.rates.uk[0].rate": {ALL: 0.0}},
    "rate 60": {"gov.hmrc.income_tax.rates.uk[0].rate": {ALL: 0.6}},
}.items():
    case(label, lambda l: show(l, sim(own + couple, reform)))


def baseline(l):
    s = sim(own + couple, {"gov.hmrc.income_tax.rates.uk[0].rate": {ALL: 0.25}})
    show(l + " reform", s)
    if s.baseline is not None:
        show(l + " baseline", s.baseline)
        show(l + " baseline clone", s.baseline.clone())
    s.set_input(G, Y, np.asarray(s.calculate(G, Y)) * 3)
    show(l + " more gifts", s)
    s.set_input("personal_pension_contributions", Y, np.full(len(np.asarray(s.calculate(G, Y))), 900.0))
    show(l + " pensions", s)
    show(l + " clone", s.clone())


case("saved", baseline)
