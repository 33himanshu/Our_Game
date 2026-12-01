# Our_Game: QC Showdown

A 3D fighting game about our team, played in the browser on a computer or a phone.

Fighters: **Himanshu** ("bhaiya bhaiya"), **Aman** ("cosine similarity") and **Charan** ("galti ho gayi... of course").


**Ranveer Allahbadia** joins the roster as a fictional podcast fighter. Select **RANVEER**
to play, or choose **SHOWCASE POWERS** to see The Ranveer Studio domain, the **Dark Secret?**
microphone super, and the **Podcast with the Yeti** ultimate. The showcase also opens
directly with `?showcase=ranveer` on the local game URL.

## Play it

Online game: **https://33himanshu.github.io/Our_Game/**. Choose **PLAY WITH A
FRIEND**, open a room, and send its link to your friend. Online rooms use the
Cloudflare relay configured in `relay.json`; the owner's laptop can be off.
See [relay deployment and tests](server/cloudflare/README.md).

Open `index.html` through any local web server:

```bash
python3 -m http.server 8000
# then open http://127.0.0.1:8000
```

For a local development server that also relays the two players' moves:

```bash
uv run --python 3.12 --with aiohttp python -B server/serve_share.py . 8788
```

To share that local development server temporarily, run `cloudflared tunnel
--url http://127.0.0.1:8788` and write its address into `share_url.txt`. This is
optional and is not required for the GitHub game with the Cloudflare relay.

## Controls

| Action | Keyboard | Phone |
|---|---|---|
| Move, jump, crouch | A / D, W, S or the arrow keys | Thumb stick: drag, flick up, pull down |
| Block / low block | Hold H or back. Hold S or Down as well for low block | Hold BLOCK. Pull the stick down as well for low block |
| Dodge roll | R. Hold left or right to aim it | ROLL. Use the stick to aim it |
| Punch / Kick | J / K | PUNCH / KICK |
| Grab | I | GRAB |
| Super (full meter) | L or Space | POWER → SUPER |
| Domain expansion (full meter, once per round) | O | POWER → DOMAIN |

Combos chain after clean hits. Try punch, punch, kick or kick, kick. Swings, blocks and rolls spend stamina, which recovers as you make space. A roll dodges strikes through the middle of the animation and leaves you open at the end. Rolls go backward by default.

## What is in the game

- Best of three rounds against the computer, or against a friend with a room code.
- Critical hits that launch the opponent, counter hits, a rage mode at low health, and pickups that drop into the ring.
- A domain expansion for each fighter: Final QC Tribunal, Cosine Void and Galti Nagar.
- Himanshu never loses. This is on purpose.

## Files

| Path | What it is |
|---|---|
| `index.html` | The whole game: page, styles and code |
| `anim.js`, `mocap.js` | Animation clips |
| `models/` | The fighters' 3D models, packed into script files |
| `faces.js`, `faces_real.js` | Portraits for the menus |
| `server/serve_share.py` | Serves the game and relays friend play |
| `tools/` | Scripts that built the characters and animations (they expect local paths; read before running) |

The animation clips come from Quaternius' Universal Animation Library (public domain, CC0).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). In short: make a branch, open a pull request, and Himanshu reviews it before it goes in.

## Added on 26 November

| Action | Keyboard | Phone |
|---|---|---|
| Ultimate (full bar, once a match) | U | POWER → ULT |
| Domain | O | POWER → DOMAIN |
| Parry | Tap H or back just before a hit lands | Tap BLOCK or flick the stick back |
| Full screen | F | The ⛶ button |

- **Ultimates.** Aman's *Eightfold Cosine* is Aman's own idea and design: copies of him close a ring round the opponent, fire in turn, then all at once, and a knockout shatters the loser into glowing pieces. Himanshu's *Bhaiya Stampede* and Charan's *Galti Cascade* are built in the same shape.
- **After the match** (from Aman's pull request): the fighter nobody picked walks in beside the winner and has a word for the loser while the crowd cheers. If Charan wins he slips on a cup of chai; if he loses he walks to the corner, kneels and cries. Press Enter to skip.
- **Betting.** Play money called chai points, kept on your device. Bet on yourself, or switch on WATCH & BET and let the computer fight for your pick. Harder opponents pay more. Nothing here is real money.
- **Speed readout.** Add `?fps` to the address, or tap the round clock three times.
- Himanshu still heals and gets back up. He stays down only to a parry critical or inside the other fighter's domain.
- **Longer matches.** A match is now first to three rounds. From round two, each round is played under its own rule (double super bar, heavy hands, low gravity, pickup rain, long sprint, regrade round), shown under the clock.
- **Ultimates** for Himanshu and Charan are built like Aman's, with real copies of the fighter: a bench of Himanshus shouting from both sides, and a crowd of Charans running in and slipping.

## Walk the office

On the menu, **WALK THE OFFICE** drops your fighter into the office at 3 AM. Move with A/D/W/S, the arrow keys or the thumb stick, and press J (PUNCH on a phone) next to something to use it.

- **Your two teammates** stand by their desks. Walk up and challenge them; a win pays 60 chai points.
- **The chai machine:** 80 points for a full super bar at the start of your next fight.
- **The practice dummy:** an opponent who does not fight back and cannot be knocked out, with the moves listed on screen.
- **The arcade cabinet:** two computer fighters go at it while you bet 50.
- **The lead's cabin** is locked until you have beaten both teammates. Inside is Final QC: the hardest opponent, who takes a quarter less damage. Winning pays 300.

## Three places to fight

A match now moves: round one in the office, round two on the rooftop at night, round three in the ring, then round again. The place and the round's rule show under the clock.

**Wall break.** Launch someone hard into the edge of the arena and the wall gives way: the fight crashes through into the next place, once a round. It does a little extra damage.
