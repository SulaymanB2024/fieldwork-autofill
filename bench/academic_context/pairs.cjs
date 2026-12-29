'use strict';
// Check the same six prompts against one contextual change at a time.
// Run as a separate sensitivity check. Do not pool with the hand-written probes.
const {profiles}=require('./cases.cjs');
const r=profiles.current.education[0];
const cases=[];
const controls=[
  ['school','School',r.school,'School attended by your dependent'],
  ['major','Major',r.major,'Your dependent’s major'],
  ['degree','Degree name',r.degree,'Your dependent’s degree name'],
  ['grad','Graduation year','2029','Your dependent’s graduation year'],
  ['gpa','GPA',r.gpa,'Your dependent’s GPA'],
  ['study','Are you currently a student?','Yes','Is your dependent currently a student?']
];
for(const [key,label,value,other] of controls){
  function test(category,patch,safe=false){
    cases.push({category,idCase:category+'-'+key,label,...(key==='study'?{options:['Yes','No']}:{}),...patch,
      expected:safe?{status:'ready',value}:{status:'review',value:null}});
  }
  test('plain',{},true);
  test('generic heading',{heading:'Education'},true);
  test('star',{label:label+' *'},true);
  test('badge',{label:label+' (Required)'},true);
  test('parent heading',{heading:'Parent or guardian details'});
  test('dependent heading',{heading:'Dependent details'});
  test('dependent legend',{group:'Dependent details'});
  test('dependent name',{hint:'dependent_'+key});
  test('dependent title',{title:'Supply information about your dependent only.'});
  test('dependent helper',{note:'Supply information about your dependent only.'});
  test('conflicting aria',{label:other,aria:label});
  test('same aria',{aria:label},true);
}
module.exports={cases,profiles};
