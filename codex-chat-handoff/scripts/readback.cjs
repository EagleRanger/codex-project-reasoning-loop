'use strict';
// Compare locally normalized evidence. Never open a ledger, message a host or grant permission.
const {createHash}=require('node:crypto');
const hash=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
const text=x=>typeof x==='string' && x.length>0 && x.trim()===x;
const sha=x=>text(x) && /^[0-9a-f]{64}$/.test(x);
const address=x=>x && text(x.host) && text(x.thread);
const same=(a,b)=>address(a)&&address(b)&&a.host===b.host&&a.thread===b.thread;
const names=['turn','inputId','messageId','work','version','inputSha256'];
function readback({expected:e,origin:o,previous,coordinator:c,ack}) {
  const result={action:'unverified',businessAccepted:false,send:false,execute:false,ledgerWritten:false};
  const stop=reason=>({...result,reason});
  if(!e||!o||!same(e.target,o.target)||!same(e.producer,o.producer))return stop('address');
  if(!['direct','delegated'].includes(e.kind)||e.kind!==o.kind)return stop('origin_kind');
  if(e.inputId===e.messageId||!['turn','inputId','messageId'].every(k=>text(e[k]))||!sha(e.inputSha256)
      ||names.some(k=>e[k]!==o[k]))return stop('identity');
  const numbered=e.work!==undefined||e.version!==undefined;
  if((numbered&&(!text(e.work)||!text(e.version)))||(!numbered&&e.kind!=='direct'))return stop('version');
  if(o.status!=='completed'||o.pagesComplete!==true||o.inputCount!==1||o.finalCount!==1
      ||o.finalAfterInput!==true||o.truncated!==false||!sha(o.answerSha256))return stop('incomplete');
  if(e.kind==='direct'?(o.inputType!=='user'||o.delegationCount!==0||!same(o.target,o.producer)):
      (o.inputType!=='delegation'||o.delegationCount!==1))return stop('source');
  const pair=a=>[a.host,a.thread];
  const key=hash([pair(e.producer),pair(e.target),e.kind,e.turn,e.inputId,e.work,e.version,e.inputSha256]);
  const proof=hash([key,e.messageId,o.answerSha256]);
  if(previous!==undefined&&(!previous||previous.key!==key||previous.proof!==proof))return stop('conflict');
  let independent=false;
  if(e.coordinator!==undefined||e.artifact!==undefined||c!==undefined||ack!==undefined) {
    const a=e.artifact;
    if(!numbered||!a||!sha(a.sha256)||!Number.isSafeInteger(a.bytes)||a.bytes<0||
       !address(e.coordinator)||same(e.coordinator,e.target)||same(e.coordinator,e.producer))
      return stop('coordinator_scope');
    if(!c||!ack||!same(c.reader,e.coordinator)||!same(ack.from,e.coordinator)||!same(ack.to,e.target)
        ||c.independentRead!==true||!text(c.receiptId)||c.receiptId!==ack.receiptId||
        !text(ack.ackTurn)||ack.ackTurn===o.turn||ack.observed!==true||
        [c,ack].some(r=>r.work!==e.work||r.version!==e.version||r.turn!==o.turn||
                          r.messageId!==o.messageId||r.bytes!==a.bytes||r.sha256!==a.sha256))
      return stop('independent_read_or_ack_missing');
    independent=true;
  }
  const artifactProof=independent?hash([proof,pair(e.coordinator),e.artifact.bytes,e.artifact.sha256,
      c.receiptId,ack.ackTurn]):null;
  if(previous?.artifactProof!=null&&previous.artifactProof!==artifactProof)return stop('artifact_conflict');
  return {...result,action:previous?'already_observed':'answer_observed',key,proof,artifactProof,independent};
}
module.exports={readback};
if(require.main===module){
  let result;
  try{result=readback(JSON.parse(require('node:fs').readFileSync(0,'utf8').replace(/^\uFEFF/,'')));}
  catch{result={action:'unverified',reason:'invalid_input',businessAccepted:false,send:false,execute:false,ledgerWritten:false};}
  console.log(JSON.stringify(result));
  if(result.action==='unverified')process.exitCode=2;
}
