'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {report} = require('./bench.js');
const trace = report();
const row = (name,blur=false)=>trace.rows.find(x=>x.name===name&&x.blurEnabled===blur);
const counts = x=>x.checks.map(c=>c.total);

test('Trace regenerates exactly, including shared guard digest',()=>{
  assert.deepEqual(trace, JSON.parse(fs.readFileSync(__dirname+'/trace.json','utf8')));
  assert.equal(trace.rows.length,10);
});

test('Startup and the later gate have distinct first signals, both stop before the no-op',()=>{
  assert.deepEqual(counts(row('startup')),[1,1]);
  assert.deepEqual(counts(row('gateTimer')),[0,1]);
  assert.equal(row('startup').first,'startup');
  assert.equal(row('gateTimer').first,'preWorkerGate');
  assert.equal(row('startup').events[0].visibility,'noBox');
  assert.equal(row('quiet').first,null);
});

test('Coarse reads conflate synchronous blur and an independent timer',()=>{
  const blur = row('blurHandler',true), timer = row('startupTimer',true);
  const coarse = r=>r.checks.filter(c=>c.phase!=='evaluatorBlurBoundary').map(c=>c.total);
  assert.deepEqual(coarse(blur),coarse(timer));
  assert.equal(blur.first,'evaluatorBlurBoundary');
  assert.equal(row('blurHandler').first,null);
  assert.equal(timer.first,'earlyRead');
  assert.deepEqual(timer.events,row('startupTimer').events);
  assert.equal(row('lateTimer').first,'lateRead');
});

test('An external form owner beats a visual ancestor, uncertain owners stay unknown',()=>{
  const [external,inside,loose,withButton,mixed,unlabeled,conflict] = row('association').events;
  assert.equal(external.association,'externalOwner');
  assert.equal(external.form,'search');
  assert.equal(external.declaredType,'omitted');
  assert.equal(external.effectiveType,'submit');
  assert.equal(inside.association,'ancestor');
  assert.equal(inside.declaredType,'submit');
  assert.equal(loose.effectiveType,'button');
  assert.equal(loose.association,'none');
  assert.equal(withButton.form,'application');
  assert.equal(withButton.effectiveType,'submit');
  for (const e of [loose,mixed,unlabeled,conflict]) assert.equal(e.form,'unknown');
  assert.equal(conflict.association,'conflict');
});

test('No DOM evidence is invented for method calls or an unrelated preceding click',()=>{
  const {events,ordinaryClicks} = row('guardMethods');
  assert.equal(ordinaryClicks,1);
  assert.deepEqual(events.map(e=>e.kind),['submit','requestSubmit']);
  for (const e of events) {
    assert.equal(e.source,'guardOnly');
    assert.equal(e.atMs,null);
    assert.equal(e.form,'unknown');
  }
});

test('Blocked callbacks stop before later listeners, an ordinary click reaches them',()=>{
  assert.ok(trace.rows.every(x=>x.lateSignals===0));
  assert.equal(row('association').ordinaryClicks,1);
});

test('Every increment is counted once and each fixture starts fresh',()=>{
  for (const r of trace.rows) {
    assert.equal(r.checks.reduce((n,c)=>n+c.added,0),r.events.length);
    assert.equal(r.first,r.checks.find(c=>c.added)?.phase??null);
    assert.deepEqual(r.events.map(e=>e.ordinal),r.events.map((_,i)=>i+1));
  }
  assert.deepEqual(row('blurHandler',true).checks.map(c=>c.added),[0,0,0,1,0,0]);
});
