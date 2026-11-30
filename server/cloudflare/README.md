# Cloudflare multiplayer relay

The game stays at https://33himanshu.github.io/Our_Game/. Its `relay.json`
points to https://qc-showdown-relay.qc-showdown-relay.workers.dev.
Players share the GitHub game link, not the relay address. The laptop and
`cloudflared` tunnel are no longer needed once this configuration is published.

Each four-letter room maps to a separate SQLite-backed Durable Object. It
accepts a host and guest and forwards the game's existing JSON messages,
including WebRTC signaling. The browser can still switch to a direct data
channel when available. Disconnections notify the other player and release
the sockets. Socket roles are stored in attachments so they survive hibernation.

## Deploy

Requires Node.js 24 and a Cloudflare account on the Workers Free plan.
The SQLite Durable Object migration is compatible with the free plan. This
project does not upgrade an account or enable a paid plan. Cloudflare's daily
free limits still apply; exceeding them can interrupt service until reset.

```sh
cd server/cloudflare
npm ci
npx wrangler login --scopes account:read user:read workers:write workers_scripts:write workers_routes:write
npm test
npm run check
npm run deploy
```

Wrangler prints the HTTPS deployment address. On first deployment Cloudflare
may need time to activate the new hostname's TLS certificate. Verify `/health`
over HTTPS and run the live tests before changing the game's `relay.json`.
If deploying to a different account, use its printed URL in `relay.json`.
Do not replace the HTTPS URL with HTTP to work around TLS provisioning.

Deploy the Worker before merging the game configuration change. Changes to
the game repository follow `CONTRIBUTING.md`: branch, test, pull request,
owner review, merge. GitHub Pages publishes the root of `main`.

## Test

```sh
# Real Workers runtime locally: rooms, inputs/state, signaling, cleanup,
# isolation, connection replacement and invalid messages.
npm test

# Same protocol checks against the deployed service (uses temporary test rooms).
RELAY_URL=https://qc-showdown-relay.qc-showdown-relay.workers.dev npm test

# Start the local relay.
npm run dev -- --port 8787
```

For browser QA, start `python3 -m http.server 8000 --bind 127.0.0.1` from the
repository root, then run:

```sh
uv run --python 3.12 --with playwright python -B server/cloudflare/test/browser.py
```

The browser test requires installed Chrome. It connects separate desktop and
phone-sized contexts, forces relay traffic, checks punches in both directions,
domain synchronization, a round transition, the invite URL and disconnection.
It shortens the round clock after the domain to test the next round. Screenshots
and results go to `/tmp/qc-cloudflare-qa` by default, configurable with `QA_OUT`.
`QA_PREVIEW=1 GAME_BASE=https://33himanshu.github.io/Our_Game/` serves checkout
assets inside the test browser under the GitHub origin. `RELAY_URL` selects the
live relay. Without `QA_PREVIEW`, assets are loaded normally from `GAME_BASE`.

## Operations

- `/health`: JSON status; `/share.json`: the game link; `/ws`: room WebSocket.
- `GAME_URL` and `ALLOWED_ORIGINS` live in `wrangler.jsonc`.
- The relay restricts browser origins, accepts text JSON up to 64 KiB, and
  reserves `_` message types for server controls. Room codes remain the game's
  existing lightweight invitation mechanism, not private authentication.
- No game state is saved to a database. Deployments or infrastructure restarts
  can disconnect an active match; create another room if that happens.
- Keep OAuth credentials out of the repository. Wrangler manages local login.
- Monitor usage in Cloudflare's Workers dashboard. The free plan is limited,
  not unlimited hosting: https://developers.cloudflare.com/durable-objects/platform/pricing/.

The Python server in `../serve_share.py` remains available for local development.
