'use strict';
const time=new Date(2026,9,8,12).getTime();
const profile={student:true,revision:1,degreeLevel:"Bachelor's",expectedGraduation:'2028-05',education:[
  {school:'Cedarplume Institute',degree:'Bachelor of Science',major:'Applied Mathematics',gpa:'3.70',gpaScale:'4.0',startDate:'2025-09',endDate:'2028-05'},
  {school:'Wrenlight College',degree:'Associate of Science',major:'Mathematics',gpa:'3.90',gpaScale:'4.0',startDate:'2023-09',endDate:'2025-06'}
]};
const labels={school:'School',major:'Field of study',degree:'Degree',gpa:'GPA out of 4.0'};
const menu=['Bachelor of Arts','Bachelor of Science','Associate of Science','Master of Arts'];
function group(id=1,keys=['school','major','degree'],{current=false,index=null}={}){
  const box='box-'+id;
  const fields=keys.map((key,i)=>{
    const attr={policy:'fact',savedKey:key,id:box+'-field-'+i,signature:box+'-'+key,before:'',required:true,untouched:true,
      visible:true,single:true,connected:true,safe:true,academicRow:index!==null,box,section:'Education',
      group:'Education',hint:key+' '+key,label:current?(key==='major'?'Current major':'Current '+labels[key]):labels[key],
      kind:key==='degree'?'select':'text',row:index??0};
    if(key==='degree')attr.options=menu.map((label,i)=>({label,value:'option-'+id+'-'+i,enabled:true}));
    return attr;
  });
  return {document:'doc-'+id,scan:'scan-'+id,page:'page-'+id,box,section:'Education',
    oneEducationSection:true,top:true,complete:true,allNative:true,sameOwner:true,noOtherContext:true,fields};
}
const basic=['school','major','degree'],withGpa=[...basic,'gpa'];
function schedule(){
  const assigned=(g,record)=>({g,record});
  const both=(n,keys)=>[0,1].map(i=>assigned(group(n+'-'+i,keys,{index:i}),i));
  // Two generic prompts with identical wording deliberately have different
  // intended answers. The student's choice is external to the ranking.
  return [
    [assigned(group(1,['school','major','gpa'],{current:true}),0)],
    [],
    both(3,basic),
    [assigned(group(4,withGpa),0)],
    [],
    [assigned(group(6,basic),1)],
    both(7,withGpa),
    [assigned(group(8,['school','major'],{current:true}),0)]
  ];
}
module.exports={profile,time,group,schedule,basic,withGpa};
