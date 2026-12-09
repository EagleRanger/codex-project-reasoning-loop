'use strict';
const { test } = require('node:test');
const a = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { spawnSync, spawn } = require('node:child_process');
const { DatabaseSync } = require('node:sqlite');
const script = path.join(__dirname, 'handoff.cjs');
function setup(t) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'chat-handoff-test-'));
  const db = path.join(dir, 'state.sqlite');
  t.after(() => {
    for (const file of [db, db+'-journal', db+'-wal', db+'-shm']) if (fs.existsSync(file)) fs.unlinkSync(file);
    fs.rmdirSync(dir);
  });
  const call = (cmd, actor, input, want) => {
    const r=spawnSync(process.execPath,[script,cmd,db,actor],{input:JSON.stringify(input),encoding:'utf8'});
    if(want) {a.equal(r.status,1);a.match(r.stderr,want);return;}
    a.equal(r.status,0,r.stderr);return JSON.parse(r.stdout);
  };
  const body={target:'worker',key:'r1',title:'Synthetic review',task:'Review sheet A at revision 1'};
  return {call,db,body};
}
test('dispatch, dedupe, evidence, visible return and revision-linked rework',t=>{
  const {call,body}=setup(t);
  const {id,digest}=call('add','planner',body);
  a.equal(call('add','planner',body).duplicate,true);
  call('add','planner',{...body,task:'different'},/different content/);
  call('status','other',{id},/Not a participant/);
  call('receive','planner',{id,digest,evidence:'receipt'},/Only the receiving role/);
  call('take','worker',{id,evidence:'idle'},/Verify actual delivery/);
  call('receive','worker',{id,digest:'false',evidence:'receipt'},/fingerprint/);
  call('receive','worker',{id,digest,evidence:'peer receipt'});
  a.equal(call('receive','worker',{id,digest,evidence:'later copy'}).receivedEvidence,'peer receipt');
  const {runId,task}=call('take','worker',{id,evidence:'prior delivered'});
  a.equal(task,body.task);
  a.equal(call('take','worker',{id,evidence:'repeat'}).task,undefined);
  a.equal(call('status','worker',{id}).runId,runId);
  a.equal(call('status','planner',{id}).runId,undefined);
  call('started','worker',{id,runId:'other',evidence:'file'},/execution number/);
  a.equal(call('resume','worker',{id,runId,evidence:'prior side effects reconciled'}).task,body.task);
  call('done','worker',{id,runId,outcome:'accepted',evidence:'not yet'},/first actual action/);
  call('started','worker',{id,runId,evidence:'first action'});
  a.equal(call('started','worker',{id,runId,evidence:'later'}).firstAction,'first action');
  const done={id,runId,evidence:'review rejected revision 1',outcome:'rework'};
  a.equal(call('done','worker',done).outcome,'rework');
  a.equal(call('done','worker',done).state,'done');
  call('done','worker',{...done,evidence:'another'},/already settled/);
  a.equal(call('status','planner',{id}).result,done.evidence);
  call('resume','worker',{id,runId,evidence:'after closure'},/claimed handoff/);
  const next=call('add','planner',{...body,key:'r2',task:'Review revised sheet A',previous:id});
  a.equal(next.previous,id);
  call('add','planner',{...body,key:'r3',previous:id},/replacement already exists/);
  call('add','other',{...body,key:'r4',previous:id},/same parties/);
  call('receive','worker',{id:next.id,digest:next.digest,evidence:'new input evidence'});
  const rerun=call('take','worker',{id:next.id,evidence:'prior revision settled'});
  call('started','worker',{id:next.id,runId:rerun.runId,evidence:'reviewed revised input'});
  const accepted=call('done','worker',{id:next.id,runId:rerun.runId,outcome:'accepted',evidence:'verified revised output'});
  a.equal(accepted.outcome,'accepted');
});
test('FIFO, withdrawal and stable readback',t=>{
  const {call,body}=setup(t);
  const x=call('add','planner',body), y=call('add','planner',{...body,key:'r2'});
  call('receive','worker',{id:y.id,digest:y.digest,evidence:'receipt'});
  call('take','worker',{id:y.id,evidence:'idle'},/earlier handoff/);
  call('cancel','planner',{id:x.id,evidence:'withdrawal'});
  a.equal(call('add','planner',body).state,'cancelled');
  const {id,runId}=call('take','worker',{id:y.id,evidence:'first withdrawn'});
  call('cancel','planner',{id,evidence:'late'},/unclaimed/);
  call('done','worker',{id,runId,outcome:'blocked',evidence:'required dependency missing'});
  a.equal(call('status','planner',{id}).outcome,'blocked');
});
test('concurrent claim emits the body exactly once',async t=>{
  const {call,body,db}=setup(t);
  const {id,digest}=call('add','planner',body);
  call('receive','worker',{id,digest,evidence:'receipt'});
  const claim=()=>new Promise((resolve,reject)=>{
    const p=spawn(process.execPath,[script,'take',db,'worker']);let out='',err='';
    p.stdout.on('data',c=>out+=c);p.stderr.on('data',c=>err+=c);
    p.on('error',reject);p.on('close',code=>code?reject(new Error(err)):resolve(JSON.parse(out)));
    p.stdin.end(JSON.stringify({id,evidence:'current slot free'}));
  });
  const rows=await Promise.all([claim(),claim()]);
  a.equal(rows.filter(x=>x.task===body.task).length,1);
});
test('existing foreign SQLite database is not initialized',t=>{
  const {call,body,db}=setup(t);
  const d=new DatabaseSync(db);d.exec('CREATE TABLE unrelated(value TEXT)');d.close();
  call('add','planner',body,/Not a compatible/);
  const check=new DatabaseSync(db,{readOnly:true});
  try {
    a.equal(check.prepare('PRAGMA application_id').get().application_id,0);
    a.deepEqual(check.prepare('SELECT name FROM sqlite_schema').all().map(x=>x.name),['unrelated']);
  } finally {check.close();}
});
test('existing ordering kernel: exact revision, save boundary, wait and dependency',()=>{
  const context={work:'sample-run',step:'write data',resume:'output index',scope:'data',version:'r1',reads:['input'],produces:['output'],safe:true};
  const rel={scope:'data',version:'r1',changes:['input']};
  const check=(context,relation)=>{
    const r=spawnSync(process.execPath,[path.join(__dirname,'handoff_order.cjs')],{encoding:'utf8',input:JSON.stringify({context,items:[{id:'demo',relation}]})});
    a.equal(r.status,0,r.stderr);return JSON.parse(r.stdout)[0].action;
  };
  a.equal(check(context,rel),'before');
  a.equal(check({...context,inFlight:true},rel),'next_safe_point');
  a.equal(check({...context,paused:true},rel),'wait');
  a.equal(check(context,{...rel,version:'r0'}),'verify');
  a.equal(check(context,{...rel,requires:['output']}),'verify');
  a.equal(check(context,{scope:'other',version:'r1',changes:['input']}),'after');
});
