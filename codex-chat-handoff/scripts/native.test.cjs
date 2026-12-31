'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const path=require('node:path'),fs=require('node:fs'),os=require('node:os');
const {execFileSync}=require('node:child_process');
const {run}=require('./native.cjs');
function fixture(t,from='local',to='durable',kind='command'){
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'handoff-check-'));
  t.after(()=>fs.rmSync(dir,{recursive:true,force:true}));
  const request={source:{hostId:from,threadId:'sender'},target:{hostId:to,threadId:'receiver'},
    work:'sample-07',version:'R1',kind,task:'检查 A < B & B > C\n仅返回建议。'};
  const meta=(hostId,id)=>({thread:{hostId,id}});
  const args={request,sender:meta(from,'sender'),destination:meta(to,'receiver')};
  const prepare=()=>run('prepare',dir,args);
  const packet=prepare();
  const msg=packet.native_send_args.prompt.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
  const incoming={type:'functionCallOutput',id:'input',namespace:'codex_app',name:'send_message_to_thread',
    output:{text:'<codex_delegation><source_thread_id>sender</source_thread_id><input>'+msg+'</input></codex_delegation>',truncated:false}};
  const answer={type:'agentMessage',id:'answer',phase:'final_answer',text:'已核对，详见差异。'};
  const turn={id:'turn',nextItemCursor:null,status:'completed',items:[incoming,answer]};
  const data={request,turnId:turn.id,snapshot:{...meta(to,'receiver'),turns:[turn]}};
  return {dir,args,packet,data,turn,incoming,answer,prepare,verify:()=>run('verify',dir,data)};
}
for(const [a,b] of [['local','local'],['local','durable'],['durable','local']]){
  test(a+' to '+b+' prepares once, verifies an exact answer, never implies acceptance',t=>{
    const f=fixture(t,a,b);
    const send=f.packet.native_send_args;
    assert.deepEqual(Object.keys(send).sort(),['hostId','prompt','threadId']);
    assert.equal(send.hostId,b);assert.equal(send.threadId,'receiver');
    assert.equal(f.prepare().native_send_args,undefined);
    f.turn.status='inProgress';assert.equal(f.verify().action,'input_observed');
    f.turn.status='completed';assert.equal(f.verify().action,'answer_observed');
    const r=f.verify();assert.equal(r.action,'already_observed');assert.equal(r.businessAccepted,false);
    f.answer.text='changed';assert.throws(f.verify,/conflict/);
  });
}
for(const [name,mutate] of [
  ['wrong host',f=>f.data.snapshot.thread.hostId='local'],
  ['wrong thread',f=>f.data.snapshot.thread.id='other'],
  ['wrong turn',f=>f.data.turnId='other'],
  ['wrong author',f=>f.incoming.output.text=f.incoming.output.text.replace('sender','other')],
  ['wrong body',f=>f.incoming.output.text=f.incoming.output.text.replace('R1','R2')],
  ['truncation',f=>f.incoming.output.truncated=true],
  ['missing page',f=>f.turn.nextItemCursor='more'],
  ['duplicate input',f=>f.turn.items.push(f.incoming)],
  ['no answer',f=>f.turn.items.pop()],
  ['commentary only',f=>f.answer.phase='commentary'],
  ['wrong order',f=>f.turn.items.reverse()],
  ['same key new body',f=>f.data.request.task='changed']
])test('blocks '+name,t=>{
  const f=fixture(t);mutate(f);assert.throws(f.verify);assert.equal(fs.readdirSync(f.dir).length,1);
});
test('same turn with another request needs an exact item marker',t=>{
  const f=fixture(t);
  f.turn.items.splice(1,0,{type:'userMessage',id:'other'});
  assert.throws(f.verify,/mixed_turn/);
  f.answer.text='【回传|input】已答';assert.equal(f.verify().action,'answer_observed');
});
test('preparation protects the original even after changing destination',t=>{
  const f=fixture(t);
  f.args.request.target.threadId='other';
  assert.throws(f.prepare,/wrong_host/);
  f.args.destination.thread.id='other';
  assert.throws(f.prepare,/conflict/);
});
test('receipt only and private file contents',t=>{
  const f=fixture(t,'durable','local','receipt');
  assert.match(f.packet.native_send_args.prompt,/只确认收件/);
  f.verify();
  for(const name of fs.readdirSync(f.dir)){
    const body=fs.readFileSync(path.join(f.dir,name),'utf8');
    assert.ok(!body.includes(f.args.request.task.split('\n')[0])&&!body.includes(f.answer.text));
  }
});
test('CLI accepts stdin, checks the matching turn and emits no duplicate prompt',t=>{
  const f=fixture(t,'local','local','revision');
  const cmd=(op,data)=>JSON.parse(execFileSync(process.execPath,[path.join(__dirname,'native.cjs'),op,f.dir,'-'],
    {windowsHide:true,input:JSON.stringify(data),encoding:'utf8'}));
  assert.equal(cmd('prepare',f.args).action,'reconcile_original');
  assert.equal(cmd('verify',f.data).action,'answer_observed');
});
