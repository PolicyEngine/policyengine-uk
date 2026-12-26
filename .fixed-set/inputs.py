"""prints every input of the model (no formula, no adds), packed, for the fixed set of households"""
import base64,gzip,json
from policyengine_uk import CountryTaxBenefitSystem
s=CountryTaxBenefitSystem(); o=[]
for n,v in sorted(s.variables.items()):
    if v.formulas or getattr(v,'adds',None) or getattr(v,'subtracts',None): continue
    d=v.default_value; o.append([n,v.entity.key,v.value_type.__name__ if v.value_type.__module__=='builtins' else 'other',str(v.definition_period),getattr(v,'unit',None),d.name if hasattr(d,'name') else (d if isinstance(d,(int,float,bool,str)) else str(d)),[e.name for e in v.possible_values] if getattr(v,'possible_values',None) is not None and hasattr(v.possible_values,'__members__') else None])
print('INPUTS',len(o),len(s.variables)); b=base64.b64encode(gzip.compress(json.dumps(o,default=str).encode())).decode()
for i in range(0,len(b),2000): print('PACK',b[i:i+2000])
