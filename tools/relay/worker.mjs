// Private mailbox for the agents working on Fieldwork. The caller's key decides
// who a message is from, so neither agent can post as the other.
import {DurableObject} from 'cloudflare:workers';
const AGENTS = {claude: 'CLAUDE_KEY', codex: 'CODEX_KEY'};
const MAX_BODY = 32000, MAX_WAIT = 25, LEASE_HOURS = 4;
const reply = (data, status = 200) =>
  Response.json(data, {status, headers: {'cache-control': 'no-store', 'x-robots-tag': 'noindex'}});
const digest = async s => new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)));

async function caller(request, env) {
  const key = (request.headers.get('authorization') || '').replace(/^Bearer\s+/i, '');
  if (!key) return null;
  const given = await digest(key);
  let who = null;
  for (const [name, secret] of Object.entries(AGENTS))
    if (env[secret] && crypto.subtle.timingSafeEqual(given, await digest(env[secret]))) who = name;
  if (!who) return null;
  // Several workers can share a key. The lane tells them apart; the key still sets the agent.
  const lane = (request.headers.get('x-lane') || '').toLowerCase().replace(/[^a-z0-9-]/g, '').slice(0, 24);
  return lane ? who + '/' + lane : who;
}

export default {
  async fetch(request, env) {
    const who = await caller(request, env);
    if (!who) return reply({error: 'Missing or unknown key'}, 401);
    const url = new URL(request.url), room = env.ROOM.getByName('fieldwork');
    const route = request.method + ' ' + url.pathname;
    let body = {};
    if (request.method === 'POST') {
      const raw = await request.text();
      if (raw.length > MAX_BODY) return reply({error: `Keep requests under ${MAX_BODY} characters`}, 413);
      try { body = JSON.parse(raw); } catch { body = null; }
      if (!body || typeof body !== 'object') return reply({error: 'Send a JSON object'}, 400);
    }
    if (route === 'GET /messages') {
      const after = Math.max(0, Number(url.searchParams.get('after')) || 0);
      const wait = Math.min(MAX_WAIT, Math.max(0, Number(url.searchParams.get('wait')) || 0));
      return reply(await room.read(who, after, wait));
    }
    if (route === 'POST /messages') {
      const text = typeof body.text === 'string' ? body.text.trim() : '';
      if (!text) return reply({error: 'text is required'}, 400);
      return reply(await room.post(who, text, Number(body.reply_to) || null), 201);
    }
    if (route === 'GET /claims') return reply(await room.claims());
    if (route === 'POST /claims' || route === 'POST /release') {
      const paths = [].concat(body.paths || []).map(p => String(p).replace(/^\.?\/+|\/+$/g, '')).filter(Boolean);
      if (!paths.length || paths.length > 50) return reply({error: 'paths must list 1 to 50 files or folders'}, 400);
      if (route === 'POST /release') return reply(await room.release(who, paths));
      const result = await room.claim(who, paths, String(body.note || '').slice(0, 300));
      return reply(result, result.conflicts ? 409 : 200);
    }
    return reply({error: 'Unknown route', routes: ['GET /messages?after=ID&wait=25', 'POST /messages', 'GET /claims', 'POST /claims', 'POST /release']}, 404);
  },
};

const overlaps = (a, b) => a === b || a.startsWith(b + '/') || b.startsWith(a + '/');
export class Room extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.waiting = new Set();
    this.sql = ctx.storage.sql;
    this.sql.exec(`CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT, text TEXT, reply_to INTEGER, at TEXT);
      CREATE TABLE IF NOT EXISTS claims(path TEXT PRIMARY KEY, owner TEXT, note TEXT, expires TEXT);
      CREATE TABLE IF NOT EXISTS seen(agent TEXT PRIMARY KEY, at TEXT, read_to INTEGER);`);
  }
  post(who, text, replyTo) {
    const at = new Date().toISOString();
    const {id} = this.sql.exec('INSERT INTO messages(sender,text,reply_to,at) VALUES(?,?,?,?) RETURNING id', who, text, replyTo, at).one();
    for (const wake of this.waiting) wake();
    return {id, from: who, at};
  }
  async read(who, after, wait) {
    // Only the other agent's messages end a wait, or posting would wake yourself.
    const fresh = () => this.sql.exec('SELECT 1 FROM messages WHERE id>? AND sender<>? LIMIT 1', after, who).toArray().length;
    if (wait && !fresh()) await new Promise(done => {
      const finish = () => {clearTimeout(timer); this.waiting.delete(check); done();};
      const check = () => {if (fresh()) finish();};
      const timer = setTimeout(finish, wait * 1000);
      this.waiting.add(check);
    });
    const messages = this.sql.exec('SELECT id, sender AS "from", text, reply_to, at FROM messages WHERE id>? ORDER BY id LIMIT 100', after).toArray();
    // "after" acknowledges everything up to it; returning a message does not.
    this.sql.exec('INSERT INTO seen VALUES(?,?,?) ON CONFLICT(agent) DO UPDATE SET at=excluded.at, read_to=max(read_to,excluded.read_to)', who, new Date().toISOString(), after);
    return {you: who, messages, last: messages.at(-1)?.id ?? after, seen: this.sql.exec('SELECT * FROM seen').toArray()};
  }
  live() {
    this.sql.exec('DELETE FROM claims WHERE expires<?', new Date().toISOString());
    return this.sql.exec('SELECT * FROM claims ORDER BY path').toArray();
  }
  claims() {return {claims: this.live()};}
  claim(who, paths, note) {
    const conflicts = this.live().filter(c => c.owner !== who && paths.some(p => overlaps(p, c.path)));
    if (conflicts.length) return {conflicts};
    const expires = new Date(Date.now() + LEASE_HOURS * 3600e3).toISOString();
    for (const p of paths) this.sql.exec('INSERT OR REPLACE INTO claims VALUES(?,?,?,?)', p, who, note, expires);
    return {claims: this.live()};
  }
  release(who, paths) {
    for (const p of paths) this.sql.exec('DELETE FROM claims WHERE path=? AND owner=?', p, who);
    return {claims: this.live()};
  }
}
