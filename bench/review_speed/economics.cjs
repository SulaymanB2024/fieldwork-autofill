'use strict';
// Symbolic examples, not measured student performance. Equal reading costs
// on both paths. Only compare the review segment, starting one Tab before it.
const assert=require('node:assert/strict');
function costs({n,nativeKeys,k,read,wait=270}){
  // Stream gives the next prompt for reading while writes are checked.
  // No action buffering. Only the next deliberate key after proof can fire.
  const site=n*read+nativeKeys*k;
  const serial=n*(read+2*k+wait);
  const staged=n*read+(n+2)*k+wait;
  const paced=k+n*(read+k)+wait+(n-1)*Math.max(0,wait-read);
  return {site,serial,staged,paced,stagedSaved:site-staged,pacedSaved:site-paced};
}
function boundary({n,nativeKeys,read,wait=270}){
  const stagedKeys=nativeKeys-n-2,pacedKeys=nativeKeys-n-1;
  return {
    stagedBreakEven:stagedKeys<=0?Infinity:wait/stagedKeys,
    pacedBreakEven:pacedKeys<=0?Infinity:(wait+(n-1)*Math.max(0,wait-read))/pacedKeys
  };
}
const rows=[];
for(const [n,nativeKeys] of [[3,6],[3,7],[6,12],[8,16]]){
  for(const read of [0,270]){
    const b=boundary({n,nativeKeys,read});
    rows.push({n,nativeKeys,read,stagedBreakEven:b.stagedBreakEven,pacedBreakEven:b.pacedBreakEven});
    const x=costs({n,nativeKeys,k:b.stagedBreakEven,read});
    const y=costs({n,nativeKeys,k:b.pacedBreakEven,read});
    assert.ok(Math.abs(x.stagedSaved)<1e-9&&Math.abs(y.pacedSaved)<1e-9);
  }
}
if(process.argv.includes('--json'))console.log(JSON.stringify(rows,null,2));
else console.table(rows);
