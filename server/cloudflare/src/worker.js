import { DurableObject } from 'cloudflare:workers';

const MAX_MESSAGE_BYTES = 64 * 1024;

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const origin = request.headers.get('Origin');
    const allowed = (env.ALLOWED_ORIGINS || '').split(',').map(s => s.trim());
    if (origin && !allowed.includes(origin)) return new Response('Origin not allowed', { status: 403 });
    const headers = {
      'Cache-Control': 'no-store',
      'Access-Control-Allow-Origin': origin || new URL(env.GAME_URL).origin,
      'Access-Control-Allow-Methods': 'GET, OPTIONS',
      'Vary': 'Origin',
    };
    if (request.method === 'OPTIONS') return new Response(null, { status: 204, headers });
    if (request.method !== 'GET') return new Response('Method not allowed', { status: 405, headers });
    if (url.pathname === '/health' || url.pathname === '/') {
      return Response.json({ ok: true, service: 'qc-showdown-relay', version: 1 }, { headers });
    }
    if (url.pathname === '/share.json') {
      return Response.json({ url: env.GAME_URL, relay: true }, { headers });
    }
    if (url.pathname !== '/ws') return new Response('Not found', { status: 404, headers });
    if (request.headers.get('Upgrade')?.toLowerCase() !== 'websocket') {
      return new Response('WebSocket required', { status: 426, headers });
    }
    const code = (url.searchParams.get('room') || '').toUpperCase();
    const role = url.searchParams.get('role');
    if (!/^[A-Z]{4}$/.test(code) || !['host', 'guest'].includes(role)) {
      return new Response('Invalid room or role', { status: 400, headers });
    }
    return env.ROOMS.get(env.ROOMS.idFromName(code)).fetch(request);
  },
};

// Each room has its own object. Socket tags/attachments survive hibernation;
// no process-local room map, database writes per frame, or keep-alive timer.
export class GameRoom extends DurableObject {
  socket(role) {
    return this.ctx.getWebSockets(role).find(ws => ws.readyState === 1 && ws.deserializeAttachment()?.active);
  }

  fetch(request) {
    const role = new URL(request.url).searchParams.get('role');
    const other = role === 'host' ? 'guest' : 'host';
    const [client, server] = Object.values(new WebSocketPair());
    if (role === 'guest' && !this.socket('host')) {
      server.accept();
      server.send(JSON.stringify({ t: '_noroom' }));
      server.close(1000, 'No host');
      return new Response(null, { status: 101, webSocket: client });
    }

    // Retain the Python relay's reconnect behavior. A replaced socket must not
    // close its replacement or deliver any late packets to the other player.
    const previous = this.socket(role);
    if (previous) {
      previous.serializeAttachment({ role, active: false });
      previous.close(1000, 'Replaced');
    }
    this.ctx.acceptWebSocket(server, [role]);
    server.serializeAttachment({ role, active: true });
    server.send(JSON.stringify({ t: '_ready' }));
    const peer = this.socket(other);
    if (peer) {
      server.send(JSON.stringify({ t: '_open' }));
      peer.send(JSON.stringify({ t: '_open' }));
    }
    return new Response(null, { status: 101, webSocket: client });
  }

  webSocketMessage(ws, message) {
    const state = ws.deserializeAttachment();
    if (!state?.active) return;
    if (typeof message !== 'string' || new TextEncoder().encode(message).byteLength > MAX_MESSAGE_BYTES) {
      this.disconnect(ws, 1009, 'Message too large or not text');
      return;
    }
    let data;
    try { data = JSON.parse(message); } catch { return; }
    // Control messages belong to the server. Game, input and WebRTC signaling
    // messages otherwise pass through unchanged for existing game clients.
    if (!data || typeof data.t !== 'string' || data.t.startsWith('_')) return;
    const peer = this.socket(state.role === 'host' ? 'guest' : 'host');
    if (peer) peer.send(message);
  }

  disconnect(ws, code = 1000, reason = 'Player left') {
    const state = ws.deserializeAttachment();
    if (!state?.active) return;
    ws.serializeAttachment({ ...state, active: false });
    const peer = this.socket(state.role === 'host' ? 'guest' : 'host');
    if (peer) {
      peer.serializeAttachment({ ...peer.deserializeAttachment(), active: false });
      try { peer.send(JSON.stringify({ t: '_close' })); } catch {}
      try { peer.close(1000, 'Other player left'); } catch {}
    }
    try { ws.close(code, reason); } catch {}
  }

  webSocketClose(ws) { this.disconnect(ws); }
  webSocketError(ws) { this.disconnect(ws, 1011, 'Connection error'); }
}
