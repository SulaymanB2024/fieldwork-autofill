"""Check the two offline prototype graders against corrupted copies of every task."""
import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'program_select'))
import installed
import paired


def check(links,programs):
    # The accepted series is the control. Each rejection must depend on a mutation.
    trials=0
    counts=Counter()
    for table,grade,arm,early in [
            (links['rows'],lambda rows:paired.description(rows,links['cycles']),'link','early'),
            (programs['rows'],installed.summarize,'program','after')]:
        grade(table)
        for index,observation in enumerate(table):
            trials+=1
            for field,value in [('offline',False),('submitted',1),('events',7 if arm=='link' else ['notAPrompt'])]:
                copied=table.copy()
                changed=copied[index]=deepcopy(observation)
                changed['late'][field]=value
                if field=='events':
                    # Both reads agree on the wrong sequence. A stability-only check would pass.
                    changed[early][field]=value
                try:
                    grade(copied)
                except ValueError:
                    counts[arm+'/'+field]+=1
                else:
                    raise ValueError(f'Accepted invalid {field} witness in {arm} row {index+1}')
        grade(table)
    if trials==0 or sum(counts.values())!=3*trials:
        raise ValueError('Incomplete fault checks')
    return dict(trials=trials,rejected=sum(counts.values()),byType=dict(counts))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('links',type=Path)
    parser.add_argument('programs',type=Path)
    args=parser.parse_args()
    print(json.dumps(check(json.loads(args.links.read_bytes()),json.loads(args.programs.read_bytes()))))
