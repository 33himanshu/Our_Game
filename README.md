# Our_Game: QC Showdown

A 3D fighting game about our team, played in the browser on a computer or a phone.

Fighters: **Himanshu**, **Aman**, **Charan**, **Big Vegas**, **Ortiz**, and **Lyra**, the emerald wind ranger.

## Lyra

Lyra carries a broad steel sword with a wrapped grip and keeps her white cape, chestnut braid,
and green eyes. SLASH/J performs sword cuts; kicks, grabs and movement use the
existing controls. She walks slightly faster than the standard fighter. Her three
confirmed sword cuts deal 6/7/11 base damage, with longer reach and slightly
slower startup than ordinary punches. Buffer the next cut during a swing;
a missed slash keeps its full active window before the follow-up starts.

- **Gale Step** (SUPER/L): a brief windup, then a short dash into one 24-damage
  sword strike. It can be blocked and misses outside its reach.
- **Emerald Tempest** (DOMAIN/O): a 6.6-second wind arena. Its opening Riposte
  counters the first frontal strike for 18 damage; grabs beat the opening.
  Five marked wind strikes deal 44 total damage if all hit. Dodge the rings,
  hold back to reduce damage, or parry three strikes to break the arena.
  Both fighters regain normal control after the opening. Once per round;
  opponents can answer with a domain clash.
- **Skyfall** (ULT/U): a launcher, three airborne sword cuts, and a grounded
  finish for 36 base damage. Once per match.

The model is an independent screenshot-inspired recreation, not a Meshy download.
Its 600 KB GLB has about 87,000 triangles. Eight directly downloaded Adobe Mixamo
clips drive her sword cuts, low attack, dash, idle, walking and hit reaction.
The counter and ultimate reuse the new cuts, aligned to their existing damage beats.
Her raised-sword guard remains a Quaternius clip; the KayKit sword follows her right hand.
Blade trails form a thin, short-lived arc and reset between swings.
The cape follows the torso; the sword hand has a fixed grip rather than finger
or cloth simulation. Face, eyelid and iris vertex colors are preserved. Skin eyelids blink over fixed eyes;
blinking freezes with the fighter during pause and hit-stop.

To rebuild with Blender (tested with 5.3):

```bash
mkdir -p tools/lyra_source/previews
blender --background --python tools/lyra_source/build_model.py
blender --background --python tools/lyra_source/prepare_mobile.py
blender --background --python tools/rig_lyra.py -- tools/lyra_source/adventurer-mobile.glb
```

The selected free weapon source and license are included under
`tools/assets/kaykit-sword/`. To regenerate the animation pack, first use `tools/export_lyra_animation.py` for
the retained Quaternius guard, then run `python3 tools/build_lyra_mixamo.py
--source-dir /path/to/local/mixamo-downloads`. Download the clips listed in
`tools/lyra_mixamo_manifest.json` from Mixamo using FBX Binary, Without Skin,
30 fps and no keyframe reduction, and name the local files as listed. The build
uses Blender to retarget the animations and retains each source hash and credit
in `LYRA_ANIM_META`. Original Mixamo FBXs are not included in the repository.

The first two steps create editable source geometry and its reduced export;
the last creates the rigged game GLB, portrait, posed preview, and validation JSON.
Run the game on a local relay server, then check desktop, phone controls and
two-player selection with `uv run --python 3.12 --with playwright python
tests/lyra_character.py http://127.0.0.1:8821/`.

[View Emerald Tempest](docs/lyra-domain.png) or
[watch the mobile gameplay preview](docs/lyra-gameplay.mp4) or
[inspect the rigged character](models/lyra-posed.png).
[Front face](docs/lyra-face-front.png) · [Right profile](docs/lyra-profile-right.png) · [Left profile](docs/lyra-profile-left.png).
Both profiles are rendered from the exported game GLB with
`tools/render_lyra_profile.py`; the complete face is bound to the head.


**Ranveer Allahbadia** joins the roster as a fictional podcast fighter. Select **RANVEER**
to play, or choose **SHOWCASE POWERS** to see The Ranveer Studio domain, the **Dark Secret?**
microphone super, and the **Podcast with the Yeti** ultimate. The showcase also opens
directly with `?showcase=ranveer` on the local game URL.

## Play it

Online game: **https://33himanshu.github.io/Our_Game/?v=2026.11.30.4**.
Friend matches verify both players have the same version before starting. Choose **PLAY WITH A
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

Choose **Defense Training** from the fighter selection screen to practice blocking,
low blocking, rolling, following a parry with a kick, and escaping a throw. The dummy repeats each
attack until you land the defense, then keeps sparring after the five drills.

When a fighter answers with a Domain Clash, each side gets one strike per beat.
Tap **Strike** or press **J** as the marker reaches gold. Hits near the middle earn
two points. The higher score wins after three beats. A tie keeps the first domain
standing.

Normal grabs can be escaped. When the throw-break prompt appears, tap **Grab**
or press **I**. A successful break pushes both fighters apart and deals no damage.

## Controls

| Action | Keyboard | Phone |
|---|---|---|
| Move, jump, crouch | A / D, W, S or the arrow keys | Thumb stick: drag, flick up, pull down |
| Block / low block | Hold H or back. Hold S or Down as well for low block | Hold the stick away from your opponent. Hold diagonally down and away for low block |
| Dodge roll | R. Hold left or right to aim it | Tap ROLL and aim with the stick, or flick the stick twice in one direction |
| Punch / Kick | J / K | PUNCH / KICK |
| Grab | I | GRAB |
| Super (full meter) | L or Space | SUPER |
| Domain expansion (full meter, once per round) | O | DOMAIN |

Combos chain after clean hits. Try punch, punch, kick or kick, kick. Swings, blocks and rolls spend stamina, which recovers as you make space. A roll dodges strikes through the middle of the animation and leaves you open at the end. The button rolls backward if you give no direction.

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
| Ultimate (full bar, once a match) | U | ULT |
| Domain | O | DOMAIN |
| Parry | Tap H or back just before a hit lands | Flick the stick back just before impact |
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
