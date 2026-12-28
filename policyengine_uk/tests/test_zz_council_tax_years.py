from policyengine_uk import Simulation


def test_years():
    out = []
    for year in [1992, 1993, 1994, 1999, 2000, 2004, 2005, 2006, 2026]:
        for region in ["SOUTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]:
            for entry in [None, False, True]:
                home = {"members": ["a"], "region": {year: region}, "council_tax_band": {year: "E"}, "council_tax_band_d_amount": {year: 1800}, "tenure_type": {year: "OWNED_OUTRIGHT"}}
                if entry is not None:
                    home["has_council_tax_disabled_band_reduction"] = {year: entry}
                try:
                    s = Simulation(situation={"people": {"a": {"age": {year: 40}}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": home}})
                    r = round(float(s.calculate("simulated_council_tax", year)[0]), 2)
                except Exception as e:
                    r = type(e).__name__ + " " + str(e)[:90].replace("\n", " ")
                out.append(f"YR {year} {region} {entry}: {r}")
    print("\n".join(out))
    assert False, "\n".join(out)
