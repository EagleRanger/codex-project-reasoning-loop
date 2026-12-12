'use strict';
const {test}=require('node:test');
const a=require('node:assert/strict');
const {readback}=require('./readback.cjs');
const {checkpoint,relation,order}=require('./handoff_order.cjs');
const target={host:'cloud',thread:'sample'},reader={host:'local',thread:'reviewer'};
const e={kind:'direct',producer:target,target,turn:'origin',inputId:'request',messageId:'answer',inputSha256:'a'.repeat(64)};
const o={...e,status:'completed',pagesComplete:true,inputCount:1,finalCount:1,finalAfterInput:true,
  truncated:false,answerSha256:'b'.repeat(64),inputType:'user',delegationCount:0};
const check=(origin=o,previous)=>readback({expected:e,origin,previous});
test('original answer, repeated observation, changed result',()=>{
 const first=check();
 a.equal(first.action,'answer_observed');
 a.equal(readback({expected:{...e,inputId:e.messageId},origin:{...o,inputId:e.messageId}}).action,'unverified');
 for(const flag of ['independent','send','execute','ledgerWritten','businessAccepted'])a.equal(first[flag],false);
 a.equal(check(o,first).action,'already_observed');
 a.equal(check({...o,answerSha256:'c'.repeat(64)},first).action,'unverified');
});
test('reject foreign, stale, truncated or mixed-origin evidence',()=>{
 for(const patch of [{target:reader},{producer:reader},{turn:'next'},{status:'active'},{inputCount:2},
  {finalCount:0},{finalCount:2},{finalAfterInput:false},{delegationCount:1},{inputType:'delegation'},
  {inputSha256:'d'.repeat(64)},{truncated:true},{pagesComplete:false},{work:'later-ack'},{version:'R0'}])
    a.equal(check({...o,...patch}).action,'unverified');
});
test('numbered delegation uses actual source',()=>{
 const binding={kind:'delegated',producer:reader,work:'example',version:'R1'};
 const payload={expected:{...e,...binding},origin:{...o,...binding,inputType:'delegation',delegationCount:1}};
 a.equal(readback(payload).action,'answer_observed');
 a.equal(readback({...payload,origin:{...payload.origin,producer:target}}).action,'unverified');
});
test('independent read requires matching owner acknowledgement',()=>{
 const task={work:'example',version:'R1'},artifact={sha256:'e'.repeat(64),bytes:20};
 const proof={...task,...artifact,turn:e.turn,messageId:e.messageId,receiptId:'receipt'};
 const expected={...e,...task,coordinator:reader,artifact},origin={...o,...task};
 const coordinator={...proof,reader,independentRead:true};
 const ack={...proof,from:reader,to:target,observed:true,ackTurn:'confirmed'};
 const data={expected,origin,coordinator,ack},prior=readback(data);
 a.equal(prior.independent,true);a.equal(prior.businessAccepted,false);
 for(const patch of [{ack:null},{coordinator:null},{ack:{...ack,version:'R2'}},
     {ack:{...ack,to:reader}},{coordinator:{...coordinator,bytes:21}},
     {coordinator:{...coordinator,sha256:'f'.repeat(64)}},{ack:{...ack,turn:'later'}}])
   a.equal(readback({...data,...patch}).action,'unverified');
 a.equal(readback({expected:{...e,...task},origin,previous:prior}).action,'unverified');
});
test('do not interrupt unaffected work, pick the earliest dependent step',()=>{
 const base={scope:'demo',work:'batch',step:'parse',resume:'next',version:'R1',safe:true,produces:['index'],
     upcoming:[{step:'verify',reads:['page']},{step:'render',produces:['page']}]};
 const decide=(patch,version='R1',changes=['page'])=>order(relation({scope:'demo',version,changes}),checkpoint({...base,...patch}));
 a.equal(decide({}).action,'before_step');a.equal(decide({}).beforeStep,'verify');
 a.equal(decide({},'R0').action,'verify');a.equal(decide({paused:true}).action,'wait');
 a.equal(decide({inFlight:true}).action,'next_safe_point');
 a.equal(decide({},'R1',['index']).action,'before');a.equal(decide({},'R1',['other']).action,'after');
});
