'use strict';
// Offline callback model. Nothing here creates browser elements or sends requests.
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const local = path.join(__dirname, '../live/guard.js');
const guard = fs.readFileSync(local, 'utf8');

function describe(event, Form) {
  const submit = event.type === 'submit';
  const button = submit ? event.submitter : event.target.closest('button,input[type=submit],[role=button]');
  const form = submit ? event.target : button?.form;
  const owner = form instanceof Form;
  const conflict = submit && button && button.form !== form;
  const association = conflict ? 'conflict' : !owner ? 'none' : submit ? 'eventTarget' :
    button.closest('form') === form ? 'ancestor' : 'externalOwner';
  const search = owner && (form.matches('[role=search]') || !!form.querySelector('input[type=search]'));
  const application = owner && (form.matches('#application-form,#application_form,#job_application_form') ||
    !!(form.querySelector('input[type=email]') && form.querySelector('input[type=file]')));
  return {association, form: conflict || application === search ? 'unknown' : search ? 'search' : 'application',
    visibility: !owner ? 'unknown' : form.getClientRects().length ? 'box' : 'noBox',
    effectiveType: button?.type ?? 'none', declaredType: button ? button.getAttribute('type') ?? 'omitted' : 'none'};
}

// Register before the shared guard. Only publish a candidate after the guard
// itself confirms the corresponding ordinal and kind. Never change a guard.
function observer(win, Form, now) {
  const events = [], checks = [];
  let pending = null;
  function read() {
    const kinds = win.testGuardInitial;
    assert.equal(kinds.length, win.testBlockedSubmissions);
    assert.deepEqual([...kinds.slice(0, events.length)], events.map(x => x.kind));
    while (events.length < kinds.length) {
      const i = events.length, kind = kinds[i];
      const event = pending?.i === i && pending.kind === kind && pending.e.defaultPrevented ?
        pending.detail : {source:'guardOnly', atMs:null, form:'unknown', association:'unknown'};
      events.push({ordinal:i+1, kind, ...event});
    }
    pending = null;
  }
  for (const kind of ['click','submit']) win.addEventListener(kind, e => {
    read();
    pending = {i:events.length, kind, e, detail:{source:'dom', atMs:now(), ...describe(e, Form)}};
  }, {capture:true, passive:true});
  function mark(phase) {
    read();
    const old = checks.at(-1)?.total ?? 0;
    for (const event of events.slice(old)) event.firstRead = phase;
    checks.push({phase, ms:now(), total:events.length, added:events.length-old});
  }
  return {mark, result:()=>({first:events[0]?.firstRead ?? null, events, checks})};
}

function fixture(name, blurEnabled) {
  const handlers = {click:[], submit:[], DOMContentLoaded:[]};
  const win = {addEventListener:(type, fn)=>handlers[type].push(fn)};
  let csp, time = 0, lateSignals = 0, ordinaryClicks = 0;
  const document = {addEventListener:win.addEventListener, createElement:()=>({}),
    head:{append:meta=>{csp=meta.content}}};
  // New prototype and counters for each synthetic document. No native methods.
  class Form {
    constructor(search, application, visible=true) {Object.assign(this,{search,application,visible})}
    matches(s) {return s === '[role=search]' && this.search}
    querySelector(s) {return this.application && ['input[type=email]','input[type=file]'].includes(s) ? {} : null}
    getClientRects() {return this.visible ? [{}] : []}
  }
  const trace = observer(win, Form, ()=>time);
  vm.runInNewContext(guard, {window:win, document, HTMLFormElement:Form});
  for (const kind of ['submit','click']) win.addEventListener(kind, e=>{
    if (e.ordinary) ordinaryClicks++; else lateSignals++;
  }, true);
  handlers.DOMContentLoaded.forEach(fn=>fn());
  assert.equal(csp,"form-action 'none'");
  function callback(type, target, submitter=null, ordinary=false) {
    const e = {type,target,submitter,ordinary,defaultPrevented:false,stopped:false,
      preventDefault(){this.defaultPrevented=true}, stopImmediatePropagation(){this.stopped=true}};
    for (const fn of handlers[type]) {fn(e); if (e.stopped) break}
    assert.equal(e.defaultPrevented,!ordinary);
    assert.equal(e.stopped,!ordinary);
  }
  const app = new Form(false,true), search = new Form(true,false,false);
  const button = (form, type, parent=form, innerText='')=>({
    form, type:type ?? 'submit', innerText, getAttribute:()=>type, closest:()=>parent});
  const click = (owner, ordinary=false)=>callback('click',{closest:()=>owner},null,ordinary);
  const submit = (form, submitter)=>callback('submit',form,submitter);
  // A deterministic clock separates the time an action was scheduled from
  // its delivery. No real timers, input values, user actions or extension.
  const queue = [];
  const schedule = (ms, fn)=>queue.push({ms,fn});
  const checkpoint = (ms, label)=>{
    while (queue.length && queue[0].ms <= ms) {
      const item = queue.shift();
      time=item.ms; item.fn();
    }
    time=ms; trace.mark(label);
  };
  if (name === 'startup') schedule(20,()=>submit(search));
  if (name === 'gateTimer') schedule(1200,()=>submit(search));
  if (name === 'startupTimer') schedule(1820,()=>submit(app));
  if (name === 'lateTimer') schedule(2390,()=>submit(app));
  if (name === 'association') {
    schedule(1500,()=>click(button(app,'button'),true));
    schedule(1510,()=>click(button(search,null,app)));
    schedule(1520,()=>click(button(app,'submit')));
    schedule(1530,()=>click(button(null,'button',null,'Submit your application')));
    schedule(1540,()=>submit(app,button(app,'submit')));
    schedule(1550,()=>submit(new Form(true,true)));
    schedule(1560,()=>submit(new Form(false,false)));
    schedule(1570,()=>submit(app,button(search,'submit')));
  }
  if (name === 'guardMethods') {
    schedule(1510,()=>click(button(app,'button'),true));
    // The guard supplies both functions on a plain stub. No real form exists.
    schedule(1550,()=>search.submit());
    schedule(2400,()=>app.requestSubmit());
  }
  checkpoint(1050,'startup');
  checkpoint(1300,'preWorkerGate');
  if (win.testBlockedSubmissions===0) {
    checkpoint(1700,'noOp');
    const fakeActive = {blur(){if (name === 'blurHandler') submit(app)}};
    if (blurEnabled) fakeActive.blur();
    checkpoint(1700,'evaluatorBlurBoundary');
    checkpoint(2150,'earlyRead');
    checkpoint(3450,'lateRead');
  }
  return {name,blurEnabled,...trace.result(),lateSignals,ordinaryClicks};
}

function report() {
  const scenarios = ['quiet','startup','gateTimer','blurHandler','startupTimer','lateTimer',
    'association','guardMethods'];
  return {kind:'synthetic-callback-order',guardSha256:createHash('sha256').update(guard).digest('hex'),
    rows:scenarios.flatMap(name=>['blurHandler','startupTimer'].includes(name) ?
      [fixture(name,false),fixture(name,true)] : [fixture(name,false)])};
}
if (require.main===module) process.stdout.write(JSON.stringify(report())+'\n');
module.exports = {fixture, report};
