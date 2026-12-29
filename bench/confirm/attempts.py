"""Record one durable reservation per scheduled observation, including deferrals."""
from contextlib import contextmanager
from datetime import datetime,timezone
from hashlib import sha256
import json
import os


@contextmanager
def exclusive(folder):
    folder.mkdir(exist_ok=True,parents=True)
    lock=folder/'.running'
    lock.mkdir()
    try:
        yield
    finally:
        lock.rmdir()


def signature(identity):
    b=json.dumps(identity,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    return sha256(b).hexdigest()


def marker(path):
    return path.with_suffix('.start')


def utc(value):
    t=datetime.fromisoformat(value)
    if t.tzinfo is None or t.utcoffset()!=timezone.utc.utcoffset(None):
        raise ValueError('Expected UTC')
    return t


def check(path,identity,row):
    started=row['startedUTC']
    if (json.loads(marker(path).read_bytes())!=dict(identity=signature(identity),startedUTC=started)
            or utc(started)>utc(row['finishedUTC'])):
        raise ValueError('Missing or inconsistent start record')


def reserve(path,identity):
    """Only a newly persisted record permits a visit. An orphan is a failure."""
    if path.exists():
        raise FileExistsError(path)
    stamp=marker(path)
    stamp.parent.mkdir(parents=True,exist_ok=True)
    try:
        file=stamp.open('x')
    except FileExistsError:
        prior=json.loads(stamp.read_bytes())
        check(path,identity,prior|dict(finishedUTC=prior['startedUTC']))
        return prior['startedUTC'],False
    with file:
        start=datetime.now(timezone.utc).isoformat()
        json.dump(dict(identity=signature(identity),startedUTC=start),file,sort_keys=True)
        file.write('\n')
        file.flush()
        os.fsync(file.fileno())
    return start,True


def inventory(folder,paths):
    expected=paths|{marker(p) for p in paths}
    actual={p for p in folder.rglob('*') if p.is_file() and p.suffix in {'.json','.start','.tmp'}}
    if actual!=expected:
        raise ValueError('Unexpected or missing observation or start record')
