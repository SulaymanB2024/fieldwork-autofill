"""Supplement the original English-only Workday label check.

The primary run remains scored verbatim. The supplemental mapping is tied to
both Workday's specific field id AND its form wrapper. Defining it after a
'City or Town' observation makes this a diagnostic for the initial guest test.
"""
from copy import deepcopy
from workday_check import guest, read, OUT

ALIASES = {
    'name--legalName--firstName':('legalName--firstName','First Name',{'given name','first name'}),
    'name--legalName--lastName':('legalName--lastName','Last Name',{'last name','family name','surname'}),
    'address--addressLine1':('addressLine1','Address Line 1',{'address line 1','street address'}),
    'address--city':('city','City',{'city','city or town','town or city'}),
    'address--countryRegion':('countryRegion','State',{'state','state or province'}),
    'address--postalCode':('postalCode','Postal Code',{'postal code','zip code','zip/postal code'}),
    'emailAddress--emailAddress':('emailAddress','Email',{'email','email address'}),
    'phoneNumber--phoneNumber':('phoneNumber','Phone Number',{'phone number'}),
}


def mapped(raw):
    data=deepcopy(raw)
    changed=[]
    for fieldid,(wrapper,title,accepted) in ALIASES.items():
        matches=[]
        for moment in ('before','early','after'):
            fields=data.get(moment,[])
            items=[x for x in fields if x['id']==fieldid and x['wrapper']=='formField-'+wrapper
                   and x['label'].strip(' *').lower() in accepted]
            if len(items)!=1 or any(x is not items[0] and x['label'].strip(' *').lower()==title.lower() for x in fields):
                break
            matches.append(items[0])
        if len(matches)==3 and len({x['label'] for x in matches})==1:
            if matches[0]['label'].strip(' *').lower()!=title.lower():
                changed.append(dict(id=fieldid,wrapper='formField-'+wrapper,label=matches[0]['label'],canonical=title))
            for item in matches:
                item['label']=title
    s=guest.score(data)
    s['unplannedChanges'].sort()
    return dict(page_id=data['page_id'],status=data['status'],literal=raw['score'],mapped=s,aliases=changed)


def summary(folder=OUT):
    return [mapped(read(p)) for p in sorted(folder.glob('fill-SW*.json' if folder==OUT else 'SW*.json'))]


if __name__=='__main__':
    print(summary())
