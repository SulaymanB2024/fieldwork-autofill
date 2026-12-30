'use strict';
// Keep the original four-arm comparison reproducible. The candidate QA run
// additionally compares the installed behavior with the archived reference.
const path=require('node:path');
const {execFileSync}=require('node:child_process');
module.exports=function inputs(current,variant,file){
  if(!process.argv.includes('--installed'))return [current,require('./variants.cjs')(variant,current)];
  const zip=path.join(__dirname,'../../versions/0.3.2.zip');
  const source='import sys,zipfile; sys.stdout.buffer.write(zipfile.ZipFile(sys.argv[1]).read(sys.argv[2]))';
  const base=execFileSync('python',['-B','-c',source,zip,'extension/'+file+'.js'],{encoding:'utf8'});
  return [base,current];
};
