"""Run python verify.py /path/to/job-autofill against the five unpacked directories."""
import csv, hashlib, sys
from pathlib import Path
root=Path(sys.argv[1])
data=Path(__file__).resolve().parents[1]/'data'
def rows(f):
 with (data/f).open(encoding='utf8',newline='') as file:
  yield from csv.DictReader(file)
def digest(p):
 return hashlib.sha256(p.read_bytes()).hexdigest()
def verify():
 n=0
 for row in rows('files.csv'):
  f=root/row['product']/row['file']
  if digest(f)!=row['sha256']: raise ValueError(f)
 for row in rows('evidence.csv'):
  f=root/row['product']/row['file']
  with f.open('rb') as source:
   source.seek(int(row['byte_start']))
   if source.read(int(row['byte_end'])-int(row['byte_start']))!=row['anchor'].encode('utf8'): raise ValueError(row['id'])
  n+=1
 print(n,'anchor bytes matched. All inventoried files matched SHA-256.')
 count=0
 for row in rows('probes.csv'):
  with (root/row['product']/row['file']).open('rb') as f:
   f.seek(int(row['byte_start']))
   text=f.read(int(row['byte_end'])-int(row['byte_start']))
  wrapped=b'class Sample { '+text+b' }' if row['wrap']=='class' else b'('+text+b');'
  if hashlib.sha256(wrapped).hexdigest()!=row['probe_sha256']: raise ValueError(row['probe'])
  if len(sys.argv)>2:
   target=Path(sys.argv[2])/row['product']/row['probe']
   target.parent.mkdir(parents=True,exist_ok=True)
   with target.open('xb') as dest: dest.write(wrapped)
  count+=1
 print(count,'REA function inputs reproduced. No JavaScript executed.')
if __name__=='__main__': verify()
