'use strict';
// Authored hypothetical choices. Every alternative is a visible label.
// This is one interdisciplinary program at a fictional school.
const profile={
  rev:8,student:true,
  education:[{major:'International Economics and Applied Mathematics',school:'Cedarplume Institute of Technology'}]
};
const options=[
  'Accounting','Applied Mathematics','Arts','Biology','Business','Computer Science',
  'Economics','English','Geography','International Economics','Linguistics',
  'Marketing','Mathematics','Music','Physics','Political Science','Public Policy','Undeclared'
];
const schools=['Cedarplume Inst. of Technology','Ravenbeam College','Thistlelark University'];
function field(n=1,{key='major',menu=key==='school'?schools:options,scope=n,exact=false,profile:p=profile}={}){
  const record=structuredClone(p.education[0]);
  const label=key==='school'?'School':['Field of Study','Major','Discipline','Course of study'][n%4];
  const listed=exact?[...menu,record[key]]:[...menu];
  const rotated=listed.slice(n%listed.length).concat(listed.slice(0,n%listed.length));
  return {
    key,policy:'fact',kind:'select',collection:'education',section:'Education',group:'',hint:'',
    label,semantic:label.toLowerCase(),required:true,record,value:record[key],row:0,
    before:'',match:exact?record[key]:null,
    single:true,visible:true,complete:true,uniqueRow:true,activeRecord:true,normalFailed:!exact,owned:true,connected:true,top:true,
    contextsChecked:true,valid:false,signature:'sig-'+n,scopeId:scope,doc:'doc-'+n,control:'c-'+n,
    options:rotated.map((label,i)=>({label,value:'opaque-'+n+'-'+i,available:true}))
  };
}
function selected(f,goal){
  const option=f.options.find(o=>o.label===goal);
  if(!option)throw Error('Target missing from authored menu');
  return {...structuredClone(f),before:option.value,valid:true};
}
function witness(f){
  const {value,label}=f.options.find(o=>o.value===f.before);
  return {source:'manual',settled:true,valid:true,label,value,readback:f.before};
}
module.exports={profile,options,schools,field,selected,witness};
