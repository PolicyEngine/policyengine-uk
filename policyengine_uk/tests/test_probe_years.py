from policyengine_uk import Simulation
def test_table():
    rows=[]
    for name,val in (("is_married",True),("is_couple",True),("relation_type","COUPLE"),("is_claimant_or_partner",None)):
        for ages in ((50,29),(50,48)):
            p={f"p{i}":{"age":{2026:a}} for i,a in enumerate(ages)}; b={"members":list(p)}
            if val is None: p["p1"]["is_claimant_or_partner"]={2026:True}
            else: b[name]={2026:val}
            s=Simulation(situation={"people":p,"benunits":{"b":b},"households":{"h":{"members":list(p)}}})
            for y in (2025,2026,2027,2028): rows.append((name,ages,y,[str(x) for x in s.calculate(name,y)],[int(x) for x in s.calculate("is_claimant_or_partner",y)]))
    print(); [print(*r) for r in rows]
    assert not rows, "\n"+"\n".join(map(str,rows))
