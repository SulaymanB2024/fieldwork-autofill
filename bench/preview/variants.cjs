'use strict';
// Restricted to an isolated offline experiment. Each exact before-image
// must occur once. Produce a new string and never edit the source tree.
const fs=require('node:fs');
const assert=require('node:assert/strict');
const replacements=[
  ['function navigate(to){','function navigate(to,deferAppRender=false){'],
  ['  } else render();\n  window.scrollTo','  } else if(!deferAppRender)render();\n  window.scrollTo'],
  ['async function inspect(){','async function inspect(initialTab){'],
  ["    const selected=await current();\n    if(epoch!==run)return;\n    tab=selected;render();",
   "    const selected=initialTab??await current();\n    if(epoch!==run)return;\n    tab=selected;render();"],
  ["$('#rescan').onclick=handle(inspect);","$('#rescan').onclick=handle(()=>inspect());"],
  ["handle(async()=>{\n  await lockedEdit(async()=>{\n    ({profile={},memory=[]",
   "handle(async()=>{\n  const opening=epoch;\n  const [selected]=await Promise.all([current(),lockedEdit(async()=>{\n    ({profile={},memory=[]"],
  ["  });\n  tab=await current();navigate('app');await inspect();",
   `  })]);
  // A switch of tab, identity or section while loading cancels automatic discovery.
  if(epoch!==opening||route!=='app'){if(!busy)navigate(route);return}
  tab=selected;
  const preview=Object.keys(profile).length>0;
  navigate('app',preview);
  if(preview)await inspect(selected);`],
];
const changes=[
  ['function section(e){','function section(e,heads){'],
  [`    const headings=all(p,':scope > :is(legend,h2,h3,h4,h5,h6,[role=heading],.section-title)');
    const heading=headings.reverse().find`,
   `    let headings=heads?.get(p);
    if(!headings){
      headings=all(p,':scope > :is(legend,h2,h3,h4,h5,h6,[role=heading],.section-title)').reverse();
      heads?.set(p,headings);
    }
    const heading=headings.find`],
  ['function describe(e,peers,checking=false){','function describe(e,peers,checking=false,inventory){'],
  ['let sec=section(e);','let sec=section(e,inventory?.heads);'],
  [`  if(e.form?.querySelector('input[type=password]')||e.closest('[role=search],nav,header,footer')`,
   `  const owner=e.form;
  let protectedForm=owner&&inventory?.protectedForms.get(owner);
  if(owner&&protectedForm===undefined){
    protectedForm=!!owner.querySelector('input[type=password]');
    inventory?.protectedForms.set(owner,protectedForm);
  }
  if(protectedForm||e.closest('[role=search],nav,header,footer')`],
  [`function tree(){
  const roots=[document],items=[];`,
   `function tree(){
  // Discard shared observations when this synchronous inventory finishes.
  // Every direct recheck and every later snapshot inspects the live tree.
  const inventory={heads:new Map(),protectedForms:new Map()};
  const inspect=(e,peers)=>describe(e,peers,false,inventory);
  const roots=[document],items=[];`],
  ['items.push(describe(e))','items.push(inspect(e))'],
  ['items.push(describe(b,peers))','items.push(inspect(b,peers))'],
  ['items.push(describe(peers[0],peers))','items.push(inspect(peers[0],peers))']
];

function proposed(variant,source){
  const edits={startup:replacements,inventory:changes}[variant];
  assert.ok(Array.isArray(edits),'Unknown arm');
  return edits.reduce((s,[from,to])=>{
    assert.equal(s.split(from).length,2,'Original snippet must occur exactly once');
    return s.replace(from,()=>to);
  },source);
}
module.exports=proposed;
if(require.main===module)process.stdout.write(proposed(process.argv[2],fs.readFileSync(0,'utf8')));
