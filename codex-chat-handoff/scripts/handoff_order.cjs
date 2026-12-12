'use strict';
const {win32} = require('node:path');

function sameScope(left,right) {
  if(left===right)return true;
  const absoluteFile=value=>typeof value==='string'&&/^(?:[A-Za-z]:[\\/]|[\\/]{2}[^\\/])/.test(value);
  if(!absoluteFile(left)||!absoluteFile(right))return false;
  return win32.normalize(left).toLowerCase()===win32.normalize(right).toLowerCase();
}

// Only explicit object/step identities from the two local records participate in ordering.
function text(value,name) {
  if(typeof value!=='string'||!value.trim()||value.length>1200)throw Error('缺少或无效的'+name);
  return value.trim();
}
function keys(value) {
  if(value===undefined)return [];
  if(!Array.isArray(value)||value.length>120||value.some(i=>typeof i!=='string'||!i.trim()||i.length>300))throw Error('依赖项须为原清单中的对象或步骤 ID');
  return [...new Set(value.map(i=>i.trim()))];
}
function relation(value) {
  if(!value)return null;
  const allowed=['scope','version','changes','requires','replyTo','afterCurrent','work','evidenceRef'];
  if(typeof value!=='object'||Array.isArray(value)||Object.keys(value).some(k=>!allowed.includes(k)))throw Error('关系字段无效，发送方不能指定抢占');
  if(value.afterCurrent!==undefined&&typeof value.afterCurrent!=='boolean')throw Error('afterCurrent 须为布尔值');
  return {scope:text(value.scope,'对象范围'),version:value.version?text(value.version,'输入版本'):null,
    changes:keys(value.changes),requires:keys(value.requires),replyTo:value.replyTo?text(value.replyTo,'原问题编号'):null,afterCurrent:value.afterCurrent===true,
    work:value.work?text(value.work,'来源原事项'):null,evidenceRef:value.evidenceRef?text(value.evidenceRef,'依据位置'):null};
}
function checkpoint(value){
  if(!value||typeof value!=='object'||Array.isArray(value))throw Error('缺少原任务断点');
  const upcoming=value.upcoming??[];
  if(!Array.isArray(upcoming)||upcoming.length>120)throw Error('后续工序须为原任务组的步骤列表');
  return {work:text(value.work,'原任务 ID'),step:text(value.step,'原步骤'),resume:text(value.resume,'返回位置'),
    scope:text(value.scope,'当前对象范围'),version:value.version?text(value.version,'当前版本'):null,
    reads:keys(value.reads),produces:keys(value.produces),waitingFor:value.waitingFor?text(value.waitingFor,'在等事件'):null,
    ...(upcoming.length&&{upcoming:upcoming.map(s=>({step:text(s?.step,'后续步骤'),reads:keys(s.reads),produces:keys(s.produces)}))}),
    safe:value.safe===true&&value.inFlight!==true&&value.paused!==true,paused:value.paused===true};
}
function order(incoming,current,{localUserNow=false}={}){
  const decision=(action,reason)=>({action,reason});
  if(current.paused)return decision('wait','原任务明确暂停');
  if(localUserNow)return decision(current.safe?'before':'next_safe_point','本对话用户明确要求先处理');
  if(!incoming||!sameScope(incoming.scope,current.scope))return decision('after','独立事项，按原队列');
  if(incoming.afterCurrent)return decision('after','已指定等待原任务交付');
  const changes=incoming.changes.filter(k=>current.reads.includes(k)||current.produces.includes(k));
  const requires=incoming.requires.filter(k=>current.produces.includes(k));
  const reply=incoming.replyTo&&incoming.replyTo===current.waitingFor;
  const affected=(current.upcoming||[]).filter(s=>incoming.changes.some(k=>s.reads.includes(k)||s.produces.includes(k)));
  const later=affected.map(s=>s.step);
  if(!changes.length&&!reply){
    if(later.length){
      const sameVersion=!!current.version&&incoming.version===current.version;
      return {action:current.safe?(sameVersion?'before_step':'verify'):'next_safe_point',
        beforeStep:later[0],affectedSteps:later,reason:sameVersion?'当前步骤可保留，在首个受影响步骤前处理':'先核后续步骤所用的版本'};
    }
    if(!requires.length&&!incoming.changes.length&&!incoming.requires.length&&incoming.work===current.work)
      return decision(current.safe?'verify':'next_safe_point','同一原事项缺少依赖证据，核原包后再决定先后');
    return decision('after',requires.length?'本项需要原步骤的产物':'当前步骤没有已证依赖');
  }
  if(!incoming.version||!current.version||incoming.version!==current.version)return decision(current.safe?'verify':'next_safe_point','对象有关，但输入版本未对齐');
  if(requires.length)return decision(current.safe?'verify':'next_safe_point','既更改本步输入，又需本步产物，先核顺序');
  return {action:current.safe?'before':'next_safe_point',
    reason:reply?'当前正在等这个问题的同版答复':'新意见会改变本步输入或产物',
    affectedSteps:[current.step,...later],changedObjects:changes};
}
module.exports={relation,checkpoint,order,sameScope};
if(require.main===module){
  try{
    const q=JSON.parse(require('node:fs').readFileSync(0,'utf8')), point=checkpoint(q.context);
    if(!Array.isArray(q.items))throw Error('缺少候选事项');
    process.stdout.write(JSON.stringify(q.items.map(item=>({id:item.id,...order(relation(item.relation),point)})))+'\n');
  }catch(e){console.error(e.message);process.exitCode=1;}
}
