'use strict';
const assert=require('node:assert/strict');
require('../extension/learning.js');
const {plan,vote,revoke}=FWLearn;
const p={website:'https://site.example',email:'test@example.invalid'};
const field={scope:'https://jobs.example/a',label:'Showcase URL',kind:'url',group:'',section:'',policy:'unknown',semantic:'showcase url',memoryId:'a',documentId:'1'};
field.learnable=plan(field,p,[]).opts;
assert.deepEqual(field.learnable,['website']);
const confirm=(id,previous,auto=true)=>vote({...field,documentId:id},p.website,'website',auto,previous,100);
const a=confirm('1');
assert.equal(plan(field,p,[a],101).verified,false);
assert.equal(plan(field,p,[confirm('1',a)],101).verified,false);
const b=confirm('2',a);
assert.equal(plan(field,p,[b],101).verified,true);
assert.equal(plan(field,p,[confirm('2',a,false)],101).verified,false);
assert.equal(plan(field,{...p,website:'https://changed.example'},[b],101).verified,false);
assert.equal(plan(field,p,revoke([b],new Set(['a'])),101).verified,false);
assert(!plan({...field,memoryId:'b'},p,[b],101).verified);
assert(!plan({...field,section:'Different section'},p,[b],101).verified);
assert(!plan(field,p,[b],31*86400000).verified);
assert(!plan({...field,policy:'suggest'},p,[b],101).verified);
assert(!plan({...field,policy:'manual'},p,[b],101).verified);
for(const semantic of ['is this your parent','what visa','your supervisor email','reference name','other person','answer if true','do not copy','bank details','legal statement']){
 assert.equal(plan({...field,semantic},p,[b],101).opts.length,0);
}
console.log('PASS consent, multiple documents, context, expiry, corrections and abstention');
