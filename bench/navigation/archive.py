"""Recheck navigation on 0.3.2 even after the live extension tree changes."""
import json
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile

import frames
import race
import refresh
from protocol import ROOT,HERE,digest


def main():
    if not __debug__:
        raise ValueError('Use normal Python')
    with tempfile.TemporaryDirectory() as directory:
        root=Path(directory)
        source=root/'extension'
        with ZipFile(ROOT/'versions/0.3.2.zip') as z:
            assert all(k.startswith('extension/') and '..' not in Path(k).parts for k in z.namelist())
            z.extractall(root)
        proof=json.loads((ROOT/'results/release_qa/0.3.2/lock.json').read_text())
        assert {p.relative_to(source).as_posix():digest(p) for p in source.rglob('*') if p.is_file()}==proof['sources']
        for module in (frames,race,refresh):
            path=ROOT/'results/navigation'/(module.__name__+'.json')
            previous=module.ROOT
            try:
                module.ROOT=root
                module.verify(path)
            finally:
                module.ROOT=previous
        subprocess.run(['node',HERE/'guide_contract.cjs',source,'--batched'],check=True)
        subprocess.run(['node',HERE/'refresh.cjs',source],check=True)


if __name__=='__main__':
    main()
