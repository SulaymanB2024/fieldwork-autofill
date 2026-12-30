'use strict';
// All URLs and visit schedules below are fictional. No browser access.
const {DAY}=require('./vocabulary.cjs');
const profile=Object.freeze({revision:1,website:'https://home.example.invalid/one',
  portfolio:'https://samples.example.invalid/one',github:'https://code.example.invalid/one',
  linkedin:'https://network.example.invalid/one'});
function tenant(n=1){
  return Object.freeze({token:n,scope:'https://portal-'+n+'.example.invalid/apply',confirmed:true});
}
function visit(owner=tenant(),label='Showcase URL',i=1,p=profile) {
  const snapshot={
    url:owner.scope+'?opening='+i,documentId:'doc-'+i,id:'url-'+i,tab:1,frame:0,
    scan:i,draftToken:100+i,signature:'question-'+i,label,
    kind:'url',section:'Your links',group:'',hint:'',description:'',placeholder:'https://',autocomplete:'url',
    policy:'unknown',status:'review',source:'profile',before:'',value:'',options:[],maxLength:-1,
    flags:{active:true,complete:true,connected:true,visible:true,blank:true,untouched:true,
      single:true,applicant:true,contextChecked:true,top:true,unique:true,native:true,sameOwner:true,enabled:true}
  };
  return {owner,profile:p,snapshot};
}
function receipt(ctx,key){
  const {snapshot:s,profile:p}=ctx;
  const row={};
  for(const k of ['documentId','id','frame','tab','draftToken','label','signature','url'])row[k]=s[k];
  row.value=p[key];row.proof=s.scan;
  return {complete:true,frames:1,unique:true,settled:true,valid:true,unchanged:true,
    confirmed:{...row,source:'confirmed',status:'filled'},preserved:{...row,status:'preserved'}};
}
// Targets are hidden from each strategy until after preview. Topics and profile
// choices are independent inputs, including the inconsistent pathways.
const words=['showcase','gallery','work examples','professional profile',
  'networking profile','developer profile','code profile','personal page'];
const baseline=['portfolio','portfolio','portfolio','linkedin','linkedin','github','github','website'];
const alt=['website','website','github','website','website','portfolio','portfolio','portfolio'];
const wrappers=['{} URL','Your {} link','Please share your {} URL','Link to your {}',
  'Provide your {} link','Enter your {} URL','Your {}','Please provide your {} URL',
  'Share your {} link','URL to your {}','Please enter your {} link','Your {} URL'];
function schedule(n,choice,sites=1,variants=n,spacing=DAY,subjects=[0]){
  const owners=Array.from({length:sites},(_,i)=>tenant(i+1));
  const rows=[];
  for(let i=0;i<n;i++){
    const owner=owners[i%sites],h=subjects[i%subjects.length];
    const label=wrappers[i%variants%wrappers.length].replace('{}',words[h]);
    rows.push({ctx:visit(owner,label,i+1),goal:choice(i,h),now:(i+1)*spacing});
  }
  return rows;
}
const ordinary=(i,h)=>baseline[h], shifted=(i,h)=>alt[h];
function streams(){
  return {
    default:schedule(8,ordinary),
    stable:schedule(8,shifted),
    fixedWording:schedule(8,shifted,1,1),
    twoWordings:schedule(8,shifted,1,2),
    singleUse:schedule(8,shifted,8),
    fourTenants:schedule(8,shifted,4),
    expires:schedule(8,shifted,1,8,31*DAY),
    oneException:schedule(8,(i,h)=>i===0?alt[h]:baseline[h]),
    drift:schedule(8,(i,h)=>i<4?alt[h]:baseline[h]),
    alternating:schedule(8,(i,h)=>i%2?baseline[h]:alt[h]),
    twoSenses:schedule(10,(i,h)=>h===0?alt[h]:baseline[h],1,10,DAY,[0,1]),
    mixed:schedule(24,(i,h)=>[0,3,5].includes(h)?alt[h]:baseline[h],1,12,DAY,[0,1,2,3,4,5,6,7]),
    sparse:schedule(24,(i,h)=>[0,3,5].includes(h)?alt[h]:baseline[h],6,12,DAY,[0,1,2,3,4,5,6,7])
  };
}
module.exports={profile,tenant,visit,receipt,schedule,ordinary,shifted,streams,words,wrappers,baseline,alt};
