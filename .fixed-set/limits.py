"""limits.py YEAR : part B of the second fixed set as households for one year: at every money limit, a pound below and a pound above, by kind of household and of income. Writes /tmp/fs/limits-YEAR.json in the form of set.json."""
import json,sys
y=int(sys.argv[1]); D=[l for l in json.load(open('/tmp/fs/cases.json'))['limits'] if not l[2].startswith('gov.local_authorities.council_tax.')]  # the 9,800 band charges of single councils aren't limits of a rule
REG=['NORTH_EAST','SCOTLAND','WALES','NORTHERN_IRELAND','LONDON','SOUTH_WEST']; H=[]
HOME={'savings','main_residential_property_purchased','additional_residential_property_purchased','non_residential_property_purchased'}
def people(k):
    a=lambda age,**x: {'age':age,**x}
    return {'single':[a(30)],'pensioner':[a(70)],'pensioner couple':[a(72,aa_category='HIGHER'),a(70)],'lone parent':[a(28),a(2,childcare_expenses=4000),a(9)],'family':[a(40),a(38,employment_income=9000,weekly_hours=16),a(3,childcare_expenses=6000),a(10),a(12)],'disabled':[a(45,pip_dl_category='ENHANCED',pip_m_category='STANDARD',is_disabled_for_benefits=True,uc_limited_capability_for_WRA=True)],'carer':[a(50,care_hours=40)]}[k]
i=0
for yy,L,n,inc,k in D:
    if yy!=y: continue
    for d in (-1,0,1):
        P=people(k); h={'region':REG[(i//3)%6],'council_tax':1500,'council_tax_band':'C','tenure_type':'RENT_FROM_COUNCIL' if i%2 else 'RENT_PRIVATELY','rent':6000}; u={}
        if inc in HOME: h[inc]=max(0,L+d); h.update({'property_purchased':True} if 'purchased' in inc else {})
        else:
            P[0][inc]=max(0,L+d)
            if inc in ('employment_income','self_employment_income'): P[0]['weekly_hours']=35 if L>9000 else 12
        if k in('family','pensioner couple'): u['is_married']=True
        H.append({'id':i,'kind':f'{k}, {inc} {L:g} {d:+d} ({n})','region':h['region'],'units':[{'people':P,'inputs':u}],'inputs':h}); i+=1
json.dump({'homes':H},open(f'/tmp/fs/limits-{y}.json','w')); print(y,len(H),'homes at limits')
