'use strict';
const fs = require('node:fs');
const path = require('node:path');

function replaceOnce(source, before, after) {
  const [a,b,...extra] = source.split(before);
  if (b === undefined || extra.length) throw Error('Source drift: ' + before.slice(0,80));
  return a + after + b;
}

function sources(root, arm) {
  const load = name => fs.readFileSync(path.join(root, name+'.js'), 'utf8');
  let engine = load('engine'), geo = load('geo'), education = load('education');
  const policy = load('policy');
  if (arm === 'remount') {
    // Experimental wake for portalled list replacement. Not safe to ship.
    engine = replaceOnce(engine,
      'if(target||!e.isConnected||records.some(r=>r.target===e)||box())wake();',
      'if(!e.isConnected||records.some(r=>r.target===e||!target||r.target!==target.parentNode)||box()!==target)wake();');
    engine = replaceOnce(engine,
      'if(target)observer.observe(target,',
      'if(target?.parentNode)observer.observe(target.parentNode,{childList:true});\n      if(target)observer.observe(target,');
  }
  if (arm === 'partial') {
    // Deliberately optimistic warm-up of an empty menu. Not safe to ship.
    education = replaceOnce(education,
      "else if(!query&&(entries.length||empty||now>=searchAt)){",
      "else if(!query&&(entries.length||empty||now>=searchAt||box?.getAttribute('aria-busy')==='false'&&/^type at least [1-9] characters?$/i.test(label(box.querySelector('[role=status]'))))){");
    // Keep even the earliest click after the original search guard.
    education = replaceOnce(education,
      'Math.ceil(changedAt+100-performance.now())',
      'Math.ceil((query?Math.max(changedAt,searchAt):changedAt)+100-performance.now())');
  }
  if (arm === 'filtered' || arm === 'combined') {
    education = replaceOnce(education, 'function list(e){', 'function list(e,possible){');
    education = replaceOnce(education,
      `  return [...box.querySelectorAll('[role=option]')].filter(o=>shown(o)&&
    !o.closest('button,input,a,[role=link],[disabled],[aria-disabled=true]')&&!o.querySelector('a,button,input'));`,
      `  const entries=[];
  for(const o of box.querySelectorAll('[role=option]')){
    // Keep the first eligible row to preserve the search trigger, then all
    // possible matches. Reread every label before each mouse event.
    if(possible&&entries.length&&!possible.has(norm(label(o))))continue;
    if(shown(o)&&!o.closest('button,input,a,[role=link],[disabled],[aria-disabled=true]')&&
       !o.querySelector('a,button,input'))entries.push(o);
  }
  return entries;`);
    education = replaceOnce(education, '  let unmatched=null;',
      `  const possible=new Set([norm(target)]),broad=k==='degree'&&level(target);
  if(broad)possible.add(broad);
  let unmatched=null;`);
    education = replaceOnce(education, '      const entries=list(e),labels=entries.map(label),',
      `      // Degree revision tracking needs the complete initial inventory.
      const entries=list(e,k==='degree'?null:possible),labels=entries.map(label),`);
    education = replaceOnce(education, '          const next=list(e);', '          const next=list(e,possible);');
    geo = replaceOnce(geo, 'const eligible=candidates.filter(o=>visible(o)&&',
      'const eligible=candidates.filter(o=>exact(o.innerText,f.geo)&&visible(o)&&');
    geo = replaceOnce(geo, "    !o.querySelector('a,button,input')&&exact(o.innerText,f.geo));",
      "    !o.querySelector('a,button,input'));");
  }
  if (arm === 'preflight' || arm === 'combined') {
    education = replaceOnce(education, '  const watch=token.menu?.(e,()=>menu(e));',
      `  // If even the target alone is rejected, no menu can match this query.
  if(resolve([target],target,k)!==0)return false;
  const watch=token.menu?.(e,()=>menu(e));`);
    geo = replaceOnce(geo, 'if(!site||!q||!clean(f.geo.state)||', 'if(!site||!q||!norm(f.geo.state)||');
  }
  if (!['base','remount','partial','filtered','preflight','combined'].includes(arm)) throw Error('unknown arm');
  // Expose only the real observer factory in this test environment.
  engine = replaceOnce(engine,'globalThis.fieldwork={run};','globalThis.fieldwork={run,menuWatch};');
  return {engine, policy, geo, education};
}
module.exports = {sources};
