const assert=require('node:assert/strict');
require('../extension/policy.js');
const file=(label,...args)=>FWPolicy.classify({label,kind:'file',...args[0]}).policy;
for(const s of ['Résumé','CV','Resume / CV*','Please attach your curriculum vitae','Lebenslauf','Currículo']){
  assert.equal(file(s),'file',s);
}
for(const s of ['Resume plus portfolio','CV / Cover letter','Résumé et lettre de motivation',
 'CV & transcripts','Combined CV and samples','CV and references','Resume plus certification',
 'Additional Resume','Other CV','Resume and photograph','Resume or writing sample','Resume plus passport',
 'CV y carta de presentación','Visa with resume','Resume and separate statement','Cover letter','Transcript',
 'Upload','', 'Resume or proposal','CV including motivation letter','Certificate with résumé']){
  assert.equal(file(s),'manual',s);
}
assert.equal(file('Resume',{hint:'cover_letter'}),'manual');
assert.equal(file('CV',{group:'Portfolio'}),'manual');
assert.equal(file('',{hint:'resume'}),'manual');
console.log('PASS standalone résumé titles, conflicting metadata, merged requests and missing labels');
