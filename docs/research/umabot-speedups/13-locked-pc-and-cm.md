# Pack steps 6 and 7: unattended runs and Champions Meeting testing (proposals, 2026-11-14)

## Step 6: running with the PC locked or in use (M7)

| Option | Packet capture (Hachimi + CarrotBlender) | Owner can use the PC | Notes |
|---|---|---|---|
| A. Own Hachimi input plugin (12-click-plugin.md) | Yes | **Yes**: game behind other windows | Best fit. Game must stay unminimised; the PC must stay unlocked (a locked session stops rendering). |
| B. `tscon <session> /dest:console` after an RDP session | Yes | No (the session is the bot's) | Lets the PC look "locked" without stopping rendering. Windows 11 **Home has no RDP host**, so this needs Pro, or a second machine. Not available here as is. |
| C. Android emulator + ADB | **No**: Hachimi on Android is affected by the platform lock-down, and the Steam account isn't the emulator's | Yes | Also a different screen layout (all templates again) and a mobile account. Ruled out. |
| D. Second PC or cloud PC | Yes (Hachimi installs there too) | Yes | Costs hardware or about $30–40 a month. |

**Proposal: A.** It needs no new hardware, keeps packet capture and frees the PC for normal use. For the 48-hour
soak, keep the PC unlocked (screen lock off, display may turn off only if capture keeps working: to be tested).
Nothing is set up until the owner picks.

## Step 7: Champions Meeting without waiting for an event (M9)

1. **Room Match → Trainers Cup**, set to the next CM course (uma.guide lists upcoming CM tracks), 1–3 of the
   owner's Umas, NPCs filling the rest, no rewards and no carats.
   - Unlock: Team Trials team rank above E3 (owner to confirm it's met).
2. **What the bot learns there:**
   - entry: room create, settings, Uma pick;
   - the race and result screens, recorded for the screen map;
   - CM's own entry and result flow later only needs a small delta.
3. **Race simulator check:** for each Room Match race, CarrotBlender gives the full `race_scenario` (per-frame
   positions and speeds). Parse it as Hakuraku's RaceDataParser does. Then compare finish order, times and
   skill activations against Umalator / Torena Sim and our own race model on the same setup.
   - Target: finish order matches in most runs before the sim drives CM team or skill choices.
4. Each live Room Match session needs the owner's OK. Room Match has no carat costs, and the carat guard stays on.
