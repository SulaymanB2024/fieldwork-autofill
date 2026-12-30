import sys,re
F=sys.argv[2].split()
tr=tb=0
for n in F:
    log=open(f'fake/{n}-{sys.argv[1]}.log').read().split('\n')
    r=sum(l.startswith('EXT') for l in log); b=len([x for l in log if l.startswith('BLANK') for x in l[6:].split(';;') if x.strip()])
    tr+=r; tb+=b; print(n,r,b,end='; ')
print('\nTOTAL',tr,'blank',tb)
