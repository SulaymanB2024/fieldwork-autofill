"""Validate one masked ballot in isolation. No other packet or site is opened."""
import argparse
import json
from pathlib import Path
import judges


def check(folder,packet):
    facts=(folder/'instructions.md').read_text().rsplit('\nAvailable facts\n\n',1)[1].split()
    items={}
    for index,line in enumerate((folder/(packet+'.tsv')).read_text().splitlines(),1):
        number,body=line.split('\t',1)
        if number!=str(index):
            raise ValueError('Packet row numbering changed')
        items[number]=dict(preset=False,required=False,matchingFacts=[])|json.loads(body)
    data=(folder/(packet+'-votes.json')).read_text()
    accepted=judges.votes(data,list(items),items,set(facts))
    print(packet,len(accepted),'explicit choices validated')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder',type=Path)
    cli.add_argument('packet',choices=['a1','a2','a3','b1','b2','b3','c'])
    args=cli.parse_args()
    check(args.folder,args.packet)
