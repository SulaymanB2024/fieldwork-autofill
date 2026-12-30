import json,re
for n in ['f-gh1','f-gh2','f-gh3','f-gh4','f-lv1','f-lv2','f-lv3','f-ab1','f-ab2','f-ab3']:
    f=json.load(open(f'runs/{n}/extension.json'))
    log=open(f'fake/{n}.log').read()
    filled=[l[6:] for l in log.split('\n') if l.startswith('EXT')]
    blank=[l for l in log.split('\n') if l.startswith('BLANK')]
    b=[x.strip() for x in blank[0][6:].split(';;') if x.strip()] if blank else []
    print(n,len(filled),len(b))
