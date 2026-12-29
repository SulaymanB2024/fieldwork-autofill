"""Check independent synthetic observations without trusting extension claims or changing fixtures."""
import ast
import hashlib
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[2]
FIXTURES=ROOT/'tests/review'
PROVENANCE='300e8b951d61e0bdb8a97a6f8c6e3a5fd5486761'
SHA='f39077afbed47b57063babf3aca4b539449df5cc72be9bd84c49b6db0e01cf82'
OBS=ROOT/'results/reviewer'
ORIGINAL=set('R04b R05b R06b R07 R08 R09 R10 R11 R12 R13 R15 R17 R19 R20 R21'.split())
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()


def cases():
    if not __debug__:
        raise ValueError('Use normal Python with assertions enabled')
    body=b''.join(p.name.encode()+b'\0'+p.read_bytes() for p in sorted(FIXTURES.glob('*.py')))
    assert hashlib.sha256(body).hexdigest()==SHA, 'Independent review fixtures changed'
    for module in ('fill','academic','panel','guards','variations'):
        tree=ast.parse((FIXTURES/('cases_'+module+'.py')).read_text())
        items,=[node.value for node in tree.body if isinstance(node,ast.Assign)
                and getattr(node.targets[0],'id',None)=='CASES']
        for case in items.elts:
            yield tuple(ast.literal_eval(x) for x in case.elts[:4])


def parse(output):
    lines=output.splitlines()
    expected=list(cases())
    assert len(expected)==len({c[0] for c in expected})==59
    assert len(lines)==len(expected)*2+2, 'Missing or interrupted case'
    rows={}
    for i,(pid,severity,area,title) in enumerate(expected):
        label,detail=lines[i*2:i*2+2]
        status=label[:5].strip()
        assert status in ('HELD','WRONG') and detail.startswith('      ') and detail.strip()
        assert label==f"{status:5} {pid:5} {severity:8} {area:13} {title}", pid
        rows[pid]=dict(passed=status=='HELD',group=area,severity=severity,prompt=title,observed=detail.strip())
    failed=[pid for pid,item in rows.items() if not item['passed']]
    assert lines[-1].startswith(f'59 cases, {len(failed)} wrong, ')
    return dict(reviewCommit=PROVENANCE,fixtureDigest=SHA,observations=rows,failed=failed,
                cases=len(expected),passed=len(expected)-len(failed))


def history():
    raw=OBS/'0.3.0.txt'
    profile=OBS/'0.3.0-profiles.json'
    assert digest(raw)=='7d767624c4f27609779a38f664248383846b1652f3b0328c604cc01655f9d846'
    assert digest(profile)=='e16b22a8672ef634f14b1bdd0a8c735f26866b80c75fe66ce793b8aa1e3b7411'
    result=parse(raw.read_text())
    assert set(result['failed'])==ORIGINAL
    p=json.loads(profile.read_text())
    original=json.loads((ROOT/'results/release_qa/0.3.0/lock.json').read_text())
    assert p['version']=='0.3.0' and p['offline'] and p['sources']==original['sources']
    assert len(p['checks'])==20 and sum(x is False for x in p['checks'].values())==14
    return result,p


if __name__=='__main__':
    item,docs=history()
    print('Preserved 0.3.0 independent review',item['passed'],'of',item['cases'],
          'and profile controls',sum(docs['checks'].values()),'of',len(docs['checks']))
