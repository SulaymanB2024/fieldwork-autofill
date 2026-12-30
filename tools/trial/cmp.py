import json,re
F='f-gh1 f-gh2 f-gh3 f-gh4 f-lv1 f-lv2 f-lv3 f-ab1 f-ab2 f-ab3'.split()
def parse(n,v):
    log=open(f'fake/{n}-{v}.log').read().split('\n')
    e=dict(l[6:].split(' = ',1) for l in log if l.startswith('EXT') and ' = ' in l)
    b=[x.strip() for l in log if l.startswith('BLANK') for x in l[6:].split(';;') if x.strip()]
    return e,b
for n in F:
    e1,b1=parse(n,'0.3.1');e3,b3=parse(n,'0.3.3')
    print('##',n,len(e1),len(b1),'|',len(e3),len(b3))
    for k in set(e1)|set(e3):
        if e1.get(k)!=e3.get(k): print('  DIFF',k[:80],'|',e1.get(k),'|',e3.get(k))
    for x in sorted(set(b3)): print('  B',x[:110])
