'use strict';
// Extracted portable subset of the project handoff queue: identity, evidence
// transitions and serialization. Native transport and host checks stay outside.
const fs = require('node:fs');
const path = require('node:path');
const { createHash, randomUUID } = require('node:crypto');
const { DatabaseSync } = require('node:sqlite');
const APP_ID = 0x43484f31;
const hash = text => createHash('sha256').update(text).digest('hex');
const now = () => new Date().toISOString();
const fail = msg => { throw new Error(msg); };
const text = (v, limit, key) => typeof v === 'string' && v.trim() &&
  v.length <= limit ? v.trim() : fail('Invalid or missing ' + key);
const role = v => /^[a-z][a-z0-9_-]{0,63}$/.test(v ?? '') ? v : fail('Invalid project role');
const evidence = x => text(x.evidence, 1600, 'evidence');
const summary = row => ({
  id: row.id, source: row.source, target: row.target, key: row.request_key,
  title: row.title, digest: row.digest, previous: row.previous_id,
  state: row.state, delivery: row.received_at ? 'received' : 'registered',
  receivedEvidence: row.receive_evidence, firstAction: row.first_action,
  outcome: row.outcome, result: row.result
});

function openLedger(file, readOnly) {
  if (!path.isAbsolute(file)) fail('Use an explicit absolute path to a separate project ledger');
  if (fs.existsSync(file) && fs.lstatSync(file).isSymbolicLink()) fail('Ledger must not be a symbolic link');
  const db = new DatabaseSync(file, { readOnly });
  try {
    db.exec('PRAGMA busy_timeout=5000; PRAGMA trusted_schema=OFF;');
    // Never initialize or upgrade a different app's SQLite database.
    if (!readOnly) db.exec('BEGIN IMMEDIATE');
    const app = db.prepare('PRAGMA application_id').get().application_id;
    if (!app && !readOnly && !db.prepare('SELECT 1 FROM sqlite_schema LIMIT 1').get()) {
      db.exec(`PRAGMA application_id=${APP_ID}; PRAGMA user_version=1;
        CREATE TABLE handoff (
          seq INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, source TEXT NOT NULL,
          target TEXT NOT NULL, request_key TEXT NOT NULL, digest TEXT NOT NULL,
          title TEXT NOT NULL, body TEXT, previous_id TEXT, state TEXT NOT NULL DEFAULT 'waiting',
          created_at TEXT NOT NULL, received_at TEXT, receive_evidence TEXT,
          claimed_at TEXT, claim_evidence TEXT, run_id TEXT, resume_evidence TEXT,
          started_at TEXT, first_action TEXT, completed_at TEXT, outcome TEXT, result TEXT,
          UNIQUE(source,target,request_key)
        );
        CREATE INDEX handoff_target_order ON handoff(target,seq);
        CREATE UNIQUE INDEX handoff_one_run ON handoff(target) WHERE state='running';
        CREATE UNIQUE INDEX handoff_one_rework ON handoff(previous_id)
          WHERE previous_id IS NOT NULL AND state!='cancelled';`);
    } else if (app !== APP_ID || db.prepare('PRAGMA user_version').get().user_version !== 1) {
      fail('Not a compatible portable handoff ledger');
    }
    if (!readOnly) db.exec('COMMIT');
    return db;
  } catch (e) { db.close(); throw e; }
}

function run(db, cmd, actor, x) {
  const get = id => db.prepare('SELECT * FROM handoff WHERE id=?').get(text(id, 40, 'id'));
  if (cmd === 'add') {
    const target = role(x.target), key = text(x.key, 240, 'key'), title = text(x.title, 160, 'title');
    if (target === actor) fail('A handoff targets another project role');
    const body = text(x.task, 32000, 'task'), previous = x.previous == null ? null : text(x.previous, 40, 'previous');
    const id = hash(JSON.stringify([actor, target, key])).slice(0, 40);
    const digest = hash(JSON.stringify([actor, target, key, title, body, previous]));
    const prior = get(id);
    if (prior) {
      if (prior.digest !== digest) fail('Same key has different content; reconcile the original');
      return { ...summary(prior), duplicate: true };
    }
    if (previous) {
      const old = get(previous);
      if (!old || old.state !== 'done' || old.outcome !== 'rework' ||
          old.source !== actor || old.target !== target) fail('Rework requires a settled original with the same parties');
      if (db.prepare("SELECT id FROM handoff WHERE previous_id=? AND state!='cancelled'").get(previous))
        fail('A replacement already exists for this rework; use its original key');
    }
    db.prepare(`INSERT INTO handoff(id,source,target,request_key,digest,title,body,previous_id,created_at)
      VALUES(?,?,?,?,?,?,?,?,?)`).run(id, actor, target, key, digest, title, body, previous, now());
    return { ...summary(get(id)), duplicate: false };
  }
  const row = get(x.id);
  if (!row || ![row.source, row.target].includes(actor)) fail('Not a participant in this handoff');
  if (cmd === 'status') return {...summary(row),
    ...(actor === row.target && row.state === 'running' ? {runId: row.run_id} : {})};
  if (cmd === 'cancel') {
    if (row.state === 'cancelled') return summary(row);
    if (row.state !== 'waiting') fail('Only an unclaimed handoff can be cancelled');
    db.prepare("UPDATE handoff SET state='cancelled',body=NULL,result=?,completed_at=? WHERE id=?")
      .run(evidence(x), now(), row.id);
    return summary(get(row.id));
  }
  if (actor !== row.target) fail('Only the receiving role can perform this transition');
  if (cmd === 'receive') {
    if (x.digest !== row.digest) fail('Delivery fingerprint mismatch');
    if (row.received_at) return summary(row);
    if (row.state !== 'waiting') fail('Receipt must match a pending handoff');
    db.prepare('UPDATE handoff SET received_at=?,receive_evidence=? WHERE id=?').run(now(), evidence(x), row.id);
  } else if (cmd === 'take') {
    if (row.state !== 'waiting') return summary(row);
    if (!row.received_at) fail('Verify actual delivery before claiming');
    const head = db.prepare("SELECT id FROM handoff WHERE target=? AND state IN ('waiting','running') ORDER BY seq LIMIT 1").get(actor);
    if (head?.id !== row.id) fail('Finish or reconcile the earlier handoff first');
    const runId = randomUUID();
    db.prepare("UPDATE handoff SET state='running',claimed_at=?,claim_evidence=?,run_id=? WHERE id=?")
      .run(now(), evidence(x), runId, row.id);
    return { ...summary(get(row.id)), runId, task: row.body };
  } else {
    if (!row.run_id || row.run_id !== x.runId) fail('Current execution number required');
    if (cmd === 'done' && row.state === 'done') {
      if (x.outcome !== row.outcome || evidence(x) !== row.result) fail('The original result is already settled');
      return summary(row);
    }
    if (row.state !== 'running') fail('Only a claimed handoff can continue');
    if (cmd === 'resume') {
      db.prepare('UPDATE handoff SET resume_evidence=? WHERE id=?').run(evidence(x), row.id);
      return { ...summary(get(row.id)), runId: row.run_id, task: row.body };
    }
    if (cmd === 'started') {
      if (!row.first_action) db.prepare('UPDATE handoff SET started_at=?,first_action=? WHERE id=?').run(now(), evidence(x), row.id);
    } else if (cmd === 'done') {
      if (!['accepted','rework','blocked'].includes(x.outcome)) fail('Invalid outcome');
      if (!row.first_action && x.outcome !== 'blocked') fail('Record the first actual action before settlement');
      db.prepare("UPDATE handoff SET state='done',body=NULL,completed_at=?,outcome=?,result=? WHERE id=?")
        .run(now(), x.outcome, evidence(x), row.id);
    } else fail('Unknown command');
  }
  return summary(get(row.id));
}

function execute(cmd, file, actor, x) {
  if (!['add','status','receive','take','resume','started','done','cancel'].includes(cmd))
    fail('Expected add|status|receive|take|resume|started|done|cancel');
  role(actor);
  if (!x || typeof x !== 'object' || Array.isArray(x)) fail('Expected a JSON object');
  const readOnly = cmd === 'status';
  const db = openLedger(file, readOnly);
  let begun = false;
  try {
    if (!readOnly) {db.exec('BEGIN IMMEDIATE'); begun = true;}
    const result = run(db, cmd, actor, x);
    if (begun) {db.exec('COMMIT'); begun = false;}
    return result;
  } catch (e) {
    if (begun) db.exec('ROLLBACK');
    throw e;
  } finally { db.close(); }
}

if (require.main === module) {
  try {
    const [cmd, db, actor, input] = process.argv.slice(2);
    const json = JSON.parse(fs.readFileSync(input ?? 0, 'utf8').replace(/^\uFEFF/, ''));
    process.stdout.write(JSON.stringify(execute(cmd, db, actor, json)) + '\n');
  } catch (error) { console.error(error.message); process.exitCode = 1; }
}
