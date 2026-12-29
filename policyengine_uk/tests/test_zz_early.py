import base64, json, zlib, warnings, pytest
from policyengine_uk import Simulation
YEARS=[1999,2000,2004,2005,2006,2010,2014]
@pytest.mark.parametrize("year",YEARS)
def test_early(year):
    warnings.simplefilter("ignore")
    a={"age":35,"employment_income":30_000,"dividend_income":9_000}; b={"age":33,"employment_income":16_000}; c={"age":6}
    w=lambda d:{k:{year:v} for k,v in d.items()}
    s=Simulation(situation={"people":{"a":w(a),"b":w(b),"c":w(c)},"benunits":{"f":{"members":["a","b","c"]}},"households":{"h":{"members":["a","b","c"]}}})
    out={}
    for n,v in sorted(s.tax_benefit_system.variables.items()):
        if v.definition_period!="year": continue
        try: x=s.calculate(n,year); out[n]=round(float(x.sum()),2) if x.dtype.kind in "fib" else "x"
        except Exception as e: out[n]=type(e).__name__[:12]
    names=sorted(out); bits="".join("1" if not isinstance(out[n],str) or out[n]=="x" else "0" for n in names)
    m=base64.b64encode(int("1"+bits,2).to_bytes(len(bits)//8+1,"big")).decode()
    with open("/tmp/zz_early.txt","a") as h: h.write(f"ZZ {year} {zlib.crc32(' '.join(names).encode())} {len(names)} {m[:330]}\nZY {year} {m[330:]} moved {out.get('taxable_dividend_income')}\n")
def test_zz_show():
    import glob; print("\n"+open("/tmp/zz_early.txt").read()); raise AssertionError("printed")
