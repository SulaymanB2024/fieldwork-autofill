import json,sys
from pathlib import Path
for n in sys.argv[1:]:
    d=Path('runs')/n
    log=Path('fake/%s.log'%n).read_text()
    if not (d/'extension.json').exists(): print('==',n,'NO RESULT',log[-300:]); continue
    print('==',n); print(log.strip()[:3500])
