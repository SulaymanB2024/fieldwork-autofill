"""Validate the scorer by checking wrong-answer and skip strategies on the development set."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import asyncio
import json
import sys

sys.dont_write_bytecode=True
import evaluate as ev

FALSE_SUCCESS="""globalThis.fieldworkRun=async function(){
 return {fields:[{label:"Email", status:"filled", value:"ok"}],complete:true,coverage:1};
};
"""
async def run(out):
    ev.checks()
    lock=json.loads(ev.POLICY.read_text())
    assert lock['locked']==ev.fingerprint()
    with TemporaryDirectory(dir=ev.OUT) as tmp:
        # Never alter or run the release product during this negative control.
        manifest={"name":"Test-only empty worker","version":"1.0","manifest_version":3,
            "optional_host_permissions":[ev.AUTH],"background":{"service_worker":"worker.js"}}
        ev.EXT=Path(tmp)
        (ev.EXT/'manifest.json').write_text(json.dumps(manifest))
        (ev.EXT/'worker.js').write_text(FALSE_SUCCESS)
        await ev.benchmark('dev',out,lock)
    summary=json.loads(out.read_text())['summary']
    assert not summary['run_errors'] and not summary['strict_passes']
    assert not summary['core'].get('correct',0)
    assert summary['core_count']==sum(summary['core'].values())
    print("The evaluator awarded zero facts and zero form passes to the false success worker.")

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,required=True)
    opts=parser.parse_args()
    if opts.out.exists():sys.exit("A separate output filename is required.")
    ev.OUT.mkdir(exist_ok=True,parents=True)
    asyncio.run(run(opts.out))
