import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';
import { readFile } from 'node:fs/promises';
import { Miniflare, convertV4MiniflareOptions } from 'miniflare';
import WebSocket from 'ws';

const ORIGIN = 'https://33himanshu.github.io';
let mf, base;
const sockets = [];
before(async () => {
  if (process.env.RELAY_URL) { base = process.env.RELAY_URL.replace(/\/$/, ''); return; }
  mf = new Miniflare(convertV4MiniflareOptions({
    workers: [{
    name: 'relay-test',
    modules: true,
    script: await readFile(new URL('../src/worker.js', import.meta.url), 'utf8'),
    compatibilityDate: '2026-11-30',
    durableObjects: { ROOMS: { className: 'GameRoom', useSQLite: true } },
    bindings: { GAME_URL: `${ORIGIN}/Our_Game/`, ALLOWED_ORIGINS: ORIGIN },
    }],
  }));
  base = (await mf.ready).origin;
});
after(async () => {
  for (const socket of sockets) socket.terminate();
  await mf?.dispose();
});

function connect(room, role) {
  const socket = new WebSocket(`${base.replace('http', 'ws')}/ws?room=${room}&role=${role}`, { origin: ORIGIN });
  sockets.push(socket);
  const messages = [];
  const pending = [];
  socket.on('message', raw => {
    const message = JSON.parse(raw);
    const i = pending.findIndex(p => p.type === message.t);
    if (i < 0) messages.push(message);
    else { const [p] = pending.splice(i, 1); clearTimeout(p.timer); p.resolve(message); }
  });
  return {
    socket, messages,
    next(type) {
      const i = messages.findIndex(m => m.t === type);
      if (i >= 0) return Promise.resolve(messages.splice(i, 1)[0]);
      return new Promise((resolve, reject) => {
        const p = { type, resolve, timer: setTimeout(() => reject(new Error(`Timed out: ${room}/${role}/${type}`)), 4000) };
        pending.push(p);
      });
    },
    send(message) { socket.send(JSON.stringify(message)); },
  };
}
async function pair(room) {
  const host = connect(room, 'host'); await host.next('_ready');
  const guest = connect(room, 'guest'); await guest.next('_ready');
  await Promise.all([host.next('_open'), guest.next('_open')]);
  return { host, guest };
}

test('health, CORS, share URL, validation and unknown endpoints', async () => {
  const response = await fetch(`${base}/health`, { headers: { Origin: ORIGIN } });
  assert.equal(response.status, 200);
  assert.equal(response.headers.get('Access-Control-Allow-Origin'), ORIGIN);
  assert.equal((await response.json()).ok, true);
  assert.deepEqual(await (await fetch(`${base}/share.json`)).json(), { url: `${ORIGIN}/Our_Game/`, relay: true });
  assert.equal((await fetch(`${base}/health`, { headers: { Origin: 'https://unrelated.example' } })).status, 403);
  assert.equal((await fetch(`${base}/health`, { method: 'OPTIONS', headers: { Origin: ORIGIN } })).status, 204);
  assert.equal((await fetch(`${base}/health`, { method: 'POST' })).status, 405);
  assert.equal((await fetch(`${base}/ws?room=ABCD&role=host`)).status, 426);
  assert.equal((await fetch(`${base}/missing`)).status, 404);
  if (mf) {
    const invalid = await mf.dispatchFetch(`${base}/ws?room=bad-long-code&role=host`, { headers: { Upgrade: 'websocket' } });
    assert.equal(invalid.status, 400);
  }
});

test('guest cannot join a missing room', async () => {
  const guest = connect('NONE', 'guest');
  assert.deepEqual(await guest.next('_noroom'), { t: '_noroom' });
});

test('host and guest exchange picks, inputs, game state and WebRTC signaling', async () => {
  const { host, guest } = await pair('PLAY');
  for (const message of [{ t: 'pick', k: 'aman' }, { t: 'in', i: { punch: true } }, { t: 'rtc', sdp: { type: 'offer', sdp: 'example' } }]) {
    guest.send(message); assert.deepEqual(await host.next(message.t), message);
  }
  const state = { t: 's', n: 42, hp: [100, 84], ev: [{ t: 'hit' }] };
  host.send(state); assert.deepEqual(await guest.next('s'), state);
});

test('independent rooms never receive each other’s packets', async () => {
  const a = await pair('ROAA'), b = await pair('ROBB');
  a.host.send({ t: 'pick', k: 'himanshu' });
  b.host.send({ t: 'pick', k: 'charan' });
  assert.equal((await a.guest.next('pick')).k, 'himanshu');
  assert.equal((await b.guest.next('pick')).k, 'charan');
  assert.equal(a.guest.messages.length, 0);
  assert.equal(b.guest.messages.length, 0);
});

test('malformed JSON and forged server messages are not forwarded', async () => {
  const { host, guest } = await pair('SAFE');
  host.socket.send('not JSON'); host.send({ t: '_close' }); host.send(null);
  host.send({ t: 'pick', k: 'aman' });
  assert.equal((await guest.next('pick')).k, 'aman');
  assert.equal(guest.messages.length, 0);
});

test('replacing a connection does not let the stale socket close the room', async () => {
  const { host, guest } = await pair('REPL');
  const replacement = connect('REPL', 'guest');
  await replacement.next('_ready');
  await Promise.all([replacement.next('_open'), host.next('_open')]);
  replacement.send({ t: 'in', i: { kick: true } });
  assert.equal((await host.next('in')).i.kick, true);
  host.send({ t: 's', n: 7 });
  assert.equal((await replacement.next('s')).n, 7);
  assert.equal(guest.socket.readyState === WebSocket.CLOSED || guest.socket.readyState === WebSocket.CLOSING, true);
  assert.equal(host.messages.some(m => m.t === '_close'), false);
});

test('disconnect notifies the peer and removes the room; the code can be reused', async () => {
  const { host, guest } = await pair('EXIT');
  host.socket.close(); await guest.next('_close');
  const orphan = connect('EXIT', 'guest'); await orphan.next('_noroom');
  const fresh = await pair('EXIT');
  fresh.guest.socket.close(); await fresh.host.next('_close');
});

test('oversized messages disconnect the sender and notify its peer', async () => {
  const { host, guest } = await pair('SIZE');
  host.send({ t: 's', payload: 'x'.repeat(65536) });
  await guest.next('_close');
});

test('sustained ordered frame traffic passes in both directions', async () => {
  const { host, guest } = await pair('FAST');
  for (let n = 0; n < 300; n++) { host.send({ t: 's', n }); guest.send({ t: 'in', n }); }
  for (let n = 0; n < 300; n++) {
    assert.equal((await guest.next('s')).n, n);
    assert.equal((await host.next('in')).n, n);
  }
});
