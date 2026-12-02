const assert = require('node:assert/strict');
const { createHmac } = require('node:crypto');
const { PGlite } = require('../../../provider/node_modules/@electric-sql/pglite');
(async () => {
 const db = new PGlite();
 try {
  await db.exec(`
   CREATE ROLE operator;
   CREATE TABLE lead (tenant text, mode text, request_id text, PRIMARY KEY (tenant, mode, request_id));
   CREATE TABLE outbox (tenant text, mode text, request_id text, PRIMARY KEY (tenant, mode, request_id),
     FOREIGN KEY (tenant, mode, request_id) REFERENCES lead);
   INSERT INTO lead VALUES ('a','live','x'),('b','live','x'),('a','test','x');
   ALTER TABLE lead ENABLE ROW LEVEL SECURITY;
   CREATE POLICY scoped ON lead TO operator USING (
     tenant = current_setting('app.tenant', true) AND mode = current_setting('app.mode', true)
   );
   GRANT SELECT, INSERT ON lead TO operator;
   GRANT SELECT, INSERT ON outbox TO operator;
   ALTER TABLE outbox ENABLE ROW LEVEL SECURITY;
   CREATE POLICY scoped_outbox ON outbox TO operator USING (
     tenant = current_setting('app.tenant', true) AND mode = current_setting('app.mode', true)
   );
   SET ROLE operator;
   SET app.tenant = 'a';
   SET app.mode = 'live';
  `);
  assert.deepEqual((await db.query('SELECT * FROM lead')).rows,[{tenant:'a',mode:'live',request_id:'x'}]);
  await assert.rejects(db.exec("INSERT INTO lead VALUES ('b','live','y')"),/row-level security/);
  const ingest = (id) => db.transaction(async tx => {
   const { rows } = await tx.query("INSERT INTO lead VALUES ('a','live',$1) ON CONFLICT DO NOTHING RETURNING request_id",[id]);
   if (rows.length) await tx.query("INSERT INTO outbox VALUES ('a','live',$1)",[id]);
  });
  await ingest('repeat');
  await ingest('repeat');
  assert.equal((await db.query("SELECT * FROM outbox WHERE request_id='repeat'")).rows.length,1);
  await assert.rejects(db.transaction(async tx => {
   await tx.exec("INSERT INTO lead VALUES ('a','live','rollback'); INSERT INTO outbox VALUES ('a','live','rollback')");
   throw Error('fixture rollback');
  }),/fixture rollback/);
  for (const table of ['lead','outbox']) assert.equal((await db.query("SELECT * FROM "+table+" WHERE request_id='rollback'")).rows.length,0);
  const signature = body => createHmac('sha256','owned-fixture-key').update('12345.'+body).digest('hex');
  assert.notEqual(signature('{"booked":true}'),signature('{"booked":false}'));
  console.log(JSON.stringify({fixture:'embedded PostgreSQL 0.6.1 / Node '+process.version,utc:new Date().toISOString(),checks:['workspace and mode read scope','cross-workspace write denied','sequential replay produces one outbox event','rollback removes lead and outbox','HMAC changes with body'],result:'PASS',limits:'Single embedded process. No production database, concurrent requests, worker or target API.'},null,2));
 } finally {await db.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
