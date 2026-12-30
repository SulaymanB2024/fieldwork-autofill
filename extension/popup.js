// The card that appears by itself on a job form. It reads nothing until a form is on the page and fills nothing until it is pressed.
(()=>{
'use strict';
if(window!==window.top||globalThis.fieldworkPopup)return;
const css=`
:host{all:initial}
*{box-sizing:border-box;margin:0}
.card,.pill{position:fixed;z-index:2147483646;top:16px;right:16px;color:#2e2a40;background:#fff;font:400 14px/1.45 "Avenir Next","Segoe UI",system-ui,sans-serif;border:1px solid #e6e2ea;box-shadow:0 1px 2px #2e2a4014,0 18px 44px -12px #2e2a4047}
.card{width:348px;max-width:calc(100vw - 24px);max-height:min(620px,calc(100vh - 32px));display:flex;flex-direction:column;border-radius:18px;animation:in .28s cubic-bezier(.2,.8,.2,1)}
@keyframes in{from{opacity:0;transform:translateY(-10px)}}
header{display:flex;align-items:center;gap:8px;padding:14px 12px 0 20px;font-weight:600;font-size:13px;color:#69647a}
header span{flex:1}
.x{width:32px;height:32px;border-radius:50%;display:grid;place-items:center;color:#69647a}
.x:hover{background:#f4f1f6}
main{padding:6px 20px 0;overflow:auto;overscroll-behavior:contain}
h2{font-size:22px;line-height:1.2;font-weight:650;letter-spacing:-.02em;text-wrap:balance;overflow-wrap:anywhere}
p{color:#5f5a70;margin-top:4px}
button{font:inherit;color:inherit;border:0;background:none;padding:0;cursor:pointer;text-align:left}
button:focus-visible,textarea:focus-visible{outline:3px solid #eb7100;outline-offset:2px}
ul{list-style:none;padding:0;margin:16px 0 0}
.facts li{display:flex;gap:10px;align-items:baseline;padding:4px 0}
.facts svg{flex:none;transform:translateY(2px)}
.facts b{font-weight:600}.facts div{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.link{color:#a84600;font-weight:600;text-decoration:underline;text-underline-offset:3px;text-decoration-thickness:1px}
.go{display:block;width:100%;min-height:48px;border-radius:12px;background:#c65300;color:#fff;font-weight:650;font-size:16px;text-align:center}
.go:hover{background:#ad4800}
footer{padding:16px 20px 16px}
footer p{text-align:center;font-size:12.5px;margin-top:10px}
.bar{height:8px;border-radius:8px;background:#f8efe8;margin-top:18px;overflow:hidden}
.bar i{display:block;height:100%;width:100%;border-radius:8px;background:#eb7100;transform-origin:left;transform:scaleX(0);transition:transform .2s linear}
.now{min-height:42px;margin-top:10px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.plain{display:block;width:100%;min-height:44px;border-radius:12px;background:#f4f1f6;font-weight:600;text-align:center}
h3{font-size:14px;font-weight:650;margin-top:18px}
.rows{margin-top:6px;border-radius:12px;background:#faf8fb}
.todo{background:#f8efe8}
.rows li+li{border-top:1px solid #2e2a4012}
.rows button{display:block;width:100%;padding:9px 12px;border-radius:12px}
.rows button:hover{background:#2e2a400a}
.rows span{display:block;color:#5f5a70;font-size:12.5px;line-height:1.35;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rows b{display:block;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.todo b{white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.more{padding:8px 0 0}
textarea{display:block;width:100%;height:300px;margin-top:12px;padding:12px;border:1px solid #cfc9d6;border-radius:12px;font:inherit;font-size:13.5px;color:inherit;background:#fff;resize:vertical}
.pair{display:flex;gap:10px}.pair .plain{flex:1}.pair .go{flex:1.4}
.pill{display:flex;align-items:center;gap:8px;min-height:44px;padding:0 16px 0 12px;border-radius:24px;font-weight:600}
.left{right:auto;left:16px}.low{top:auto;bottom:16px}
@media(max-width:560px){.card{top:12px;right:12px;left:12px;width:auto;max-height:min(480px,62vh)}.pill{top:12px;right:12px}.left{left:12px;right:auto}.low{top:auto;bottom:12px}h2{font-size:20px}}
@media(prefers-reduced-motion:reduce){.card{animation:none}.bar i{transition:none}}
`;
const h=(tag,props={},...kids)=>{
  const e=document.createElement(tag);
  for(const [k,v] of Object.entries(props))if(k==='on')e.addEventListener('click',ev=>{if(ev.isTrusted)v()});else if(k==='class')e.className=v;else e.setAttribute(k,v);
  e.append(...kids.flat().filter(x=>x!=null&&x!==false));return e;
};
const svg=(size,paths)=>{
  const NS='http://www.w3.org/2000/svg',s=document.createElementNS(NS,'svg');
  for(const [k,v] of Object.entries({width:size,height:size,viewBox:'0 0 32 32',fill:'none','aria-hidden':'true'}))s.setAttribute(k,v);
  for(const a of paths){const p=document.createElementNS(NS,'path');for(const [k,v] of Object.entries(a))p.setAttribute(k,v);s.append(p)}
  return s;
};
const mark=()=>svg(22,[{d:'M10 1h12a9 9 0 0 1 9 9v12a9 9 0 0 1-9 9H10a9 9 0 0 1-9-9V10a9 9 0 0 1 9-9Z',fill:'#2e2a40'},{d:'M8 10h16M8 16h8',stroke:'#fff','stroke-width':'3.4','stroke-linecap':'round'},{d:'m14 22 3.5 3.5L25 17',stroke:'#eb7100','stroke-width':'3.4','stroke-linecap':'round','stroke-linejoin':'round'}]);
const tick=()=>svg(14,[{d:'m4 17 8 8L28 7',stroke:'#c65300','stroke-width':'5','stroke-linecap':'round','stroke-linejoin':'round'}]);
const cross=()=>svg(14,[{d:'m6 6 20 20M26 6 6 26',stroke:'currentColor','stroke-width':'3.6','stroke-linecap':'round'}]);

const host=document.createElement('div'),root=host.attachShadow({mode:'closed'}),sheet=new CSSStyleSheet();
sheet.replaceSync(css);root.adoptedStyleSheets=[sheet];
// Typing in the card is not typing in the form.
for(const t of ['keydown','keyup','keypress','input','change','beforeinput','paste'])host.addEventListener(t,e=>e.stopPropagation());
const state={view:'',look:null,letter:'',useLetter:true,done:null,progress:null,small:false,all:false,edit:''};
let busy=false,dismissed='',page='';
const ask=(op,extra={})=>chrome.runtime.sendMessage({op:'popup:'+op,...extra}).then(r=>{if(!r||r.error)throw Error(r?.error||'Fieldwork was updated. Reload this page.');return r});
const show=f=>()=>{ask('show',{id:f.id,documentId:f.documentId}).catch(()=>{});if(innerWidth<=560){state.small=true;draw()}};
const say=(view,extra)=>{Object.assign(state,{view,small:false},extra);draw()};

function close(){dismissed=page;host.remove()}
const top=()=>h('header',{},mark(),h('span',{},'Fieldwork'),h('button',{class:'x','aria-label':'Close Fieldwork',on:close},cross()));
const rows=(list,todo)=>h('ul',{class:'rows'+(todo?' todo':'')},list.map(f=>h('li',{},h('button',{title:'Show this question on the page',on:show(f)},todo?h('b',{},f.label):[h('span',{},f.label),h('b',{},f.value||'Checked')]))));
const views={
  setup:()=>[h('main',{},h('h2',{},'Fill applications in one press'),h('p',{},'Add your details and résumé once. They stay in this browser.')),
    h('footer',{},h('button',{class:'go',on:()=>ask('panel').catch(fail)},'Add my details'))],
  ready:()=>{
    const {look}=state,job=[look.job.title,look.job.company].filter(Boolean).join(' at ');
    return [h('main',{},h('h2',{},'Fill this application'),job&&h('p',{},job),h('ul',{class:'facts'},
      h('li',{},tick(),h('div',{},h('b',{},'Answers'),' from '+(look.name?look.name+'’s':'your')+' profile')),
      look.wantsResume&&h('li',{},look.resume?tick():cross(),h('div',{},h('b',{},'Résumé'),' '+(look.resume||'not added yet')),!look.resume&&h('button',{class:'link',on:()=>ask('panel').catch(fail)},'Add')),
      look.wantsLetter&&state.letter&&h('li',{},state.useLetter?tick():cross(),h('div',{},h('b',{},'Cover letter'),state.useLetter?' written for this job':' left out'),h('button',{class:'link',on:()=>say('letter')},state.useLetter?'Read or edit':'Add')))),
      h('footer',{},h('button',{class:'go',on:go},'Fill everything'),h('p',{},'You check it and press submit.'))];
  },
  letter:()=>{
    const box=h('textarea',{'aria-label':'Cover letter',spellcheck:'true'});box.value=state.letter;
    return [h('main',{},h('h2',{},'Your cover letter'),h('p',{},'Built only from your résumé and profile.'),box),h('footer',{},h('div',{class:'pair'},
      h('button',{class:'plain',on:()=>say('ready',{letter:box.value,useLetter:false})},'Leave it out'),
      h('button',{class:'go',on:()=>say('ready',{letter:box.value,useLetter:!!box.value.trim()})},'Use this letter')))];
  },
  filling:()=>{
    const p=state.progress||{};
    return [h('main',{},h('h2',{},p.file?'Attaching your files':p.total?`Filling ${Math.min(p.done+1,p.total)} of ${p.total}`:'Reading the form'),h('div',{class:'bar'},h('i',{})),h('p',{class:'now'},p.file||p.label||' ')),
      h('footer',{},h('button',{class:'plain',on:()=>ask('stop').catch(()=>{})},'Stop'))];
  },
  done:()=>{
    const d=state.done,check=state.all?d.check:d.check.slice(0,3),attached=d.files.length?d.files.join(' and ')+' attached. ':'';
    return [h('main',{},h('h2',{},d.stopped?`Stopped after ${d.filled} answers`:`${d.filled} answers filled in ${d.seconds} second${d.seconds===1?'':'s'}`),
      h('p',{},attached+(d.left.length?'':'Look it over, then submit.')),
      d.left.length?[h('h3',{},d.left.length===1?'1 question needs you':d.left.length+' questions need you'),rows(d.left,true)]:null,
      check.length?[h('h3',{},'Worth a glance'),rows(check),d.check.length>check.length&&h('button',{class:'link more',on:()=>say('done',{all:true})},`Show all ${d.check.length}`)]:null,
      d.optional?h('p',{},`${d.optional} optional question${d.optional===1?'':'s'} left blank.`):null),
      h('footer',{},d.left.length?h('button',{class:'go',on:show(d.left[0])},d.left.length===1?'Take me to it':'Take me to the first one'):h('button',{class:'go',on:()=>{state.small=true;draw()}},'Got it'),
        !d.usual&&h('p',{},h('button',{class:'link',on:()=>ask('panel').catch(fail)},'Answer the usual questions once')))];
  },
  problem:()=>[h('main',{},h('h2',{},'That didn’t finish'),h('p',{},state.error)),h('footer',{},h('button',{class:'go',on:go},'Fill again'))]
};
const fail=e=>say('problem',{error:e.message});
function draw(){
  if(!state.view)return;
  if(!host.isConnected)document.documentElement.append(host);
  const words=state.view==='done'?(state.done.left.length?state.done.left.length+' left for you':'Filled'):'Fieldwork';
  root.replaceChildren(state.small?h('button',{class:'pill','aria-label':'Open Fieldwork. '+words,on:()=>{state.small=false;state.kept=true;draw()}},mark(),words):
    h('section',{class:'card',role:'region','aria-label':'Fieldwork',...(state.drawn===state.view?{style:'animation:none'}:{})},top(),...views[state.view]()));
  state.drawn=state.view;
  const p=state.progress,bar=root.querySelector('.bar i');
  if(bar)bar.style.transform=`scaleX(${p?.file?1:p?.total?p.done/p.total:.02})`;
  if(!busy)clear();
}
// The site's own submit button always stays reachable.
const sends=()=>[...document.querySelectorAll('button,input[type=submit],[role=button]')].filter(e=>e!==host&&(e.type==='submit'||/^\s*(?:submit|send|apply|next|continue|save and continue)\b/i.test(e.innerText||e.value||'')));
const over=(a,b)=>b.width>0&&a.left<b.right+6&&a.right>b.left-6&&a.top<b.bottom+6&&a.bottom>b.top-6;
function clear(){
  const box=root.firstElementChild;if(!box)return;
  const all=sends().map(e=>e.getBoundingClientRect()),hit=()=>{const r=box.getBoundingClientRect();return all.some(b=>over(r,b))};
  if(!state.small){if(hit()&&!state.kept){state.small=true;draw()}return}
  for(const place of ['pill','pill left','pill low','pill left low']){box.className=place;if(!hit())return}
}
let frame=0;
const moved=()=>{frame||=requestAnimationFrame(()=>{frame=0;if(host.isConnected&&!busy)clear()})};
addEventListener('scroll',()=>{state.kept=false;moved()},{passive:true,capture:true});addEventListener('resize',moved);

globalThis.fieldworkProgress=p=>{
  if(state.view!=='filling')return;
  state.progress=p;
  const title=root.querySelector('h2'),bar=root.querySelector('.bar i'),now=root.querySelector('.now');
  if(!bar)return draw();
  title.textContent=`Filling ${Math.min(p.done+1,p.total)} of ${p.total}`;bar.style.transform=`scaleX(${p.done/p.total})`;now.textContent=p.label||'';
};
chrome.runtime.onMessage.addListener((m,sender)=>{if(sender.id===chrome.runtime.id&&m.op==='popup:file'&&state.view==='filling')say('filling',{progress:{file:m.name}})});
async function go(){
  if(busy)return;
  busy=true;say('filling',{progress:null,done:null,all:false});
  const from=page;
  try{
    const done=await ask('go',{letter:state.useLetter?state.letter:''});
    busy=false;
    if(done.setup)say('setup');else if(done.stopped&&!done.filled)say('ready');else if(from===page)say('done',{done});
  }catch(e){busy=false;fail(e)}
}
// An application form: a few questions, one of them a name, email or résumé. Sign-in pages are the student's own.
const seen=e=>e.type==='file'||e.offsetParent!==null&&e.getClientRects().length>0;
function form(){
  const fields=[...document.querySelectorAll('input,select,textarea')].filter(e=>!/^(?:hidden|search|submit|button|image|reset)$/.test(e.type)&&seen(e));
  if(fields.some(e=>e.type==='password'))return false;
  if(document.querySelector('[data-automation-id^="applyFlow"]'))return fields.length>0;
  return fields.length>2&&fields.some(e=>e.type==='file'||e.type==='email'||/first.?name|last.?name|full.?name|e-?mail|resume/i.test([e.name,e.id,e.autocomplete,e.getAttribute('aria-label')].join(' ')));
}
const where=()=>location.origin+location.pathname+'|'+(document.querySelector('[data-automation-id^="applyFlow"][data-automation-id$="Page"]')?.dataset.automationId||'');
async function check(){
  if(busy)return;
  const here=where();
  if(here!==page){page=here;Object.assign(state,{view:'',look:null,done:null,kept:false,small:false});host.remove()}
  if(state.view||dismissed===page||document.hidden||!form())return;
  busy=true;
  try{
    const look=await ask('look');busy=false;
    if(where()!==here||dismissed===here)return void setTimeout(check,50);
    if(look.setup)say('setup');else if(look.total>1)say('ready',{look,letter:look.letter,useLetter:!!look.letter});
  }catch(e){busy=false;if(!/updated|invalidated/i.test(e.message))setTimeout(check,3000)}
}
let timer;
const later=()=>{clearTimeout(timer);timer=setTimeout(check,250)};
new MutationObserver(later).observe(document.documentElement,{childList:true,subtree:true});
document.addEventListener('visibilitychange',later);
globalThis.fieldworkPopup={root,host,state};
check();
})();
