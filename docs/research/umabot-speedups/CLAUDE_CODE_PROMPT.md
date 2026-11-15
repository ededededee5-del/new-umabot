# Prompt to paste into Claude Code

I've added a research pack at `research/umabot-speedups/` (README.md first, then 00-SUMMARY.md and 09-milestone-impact.md; full source list in sources.json). Use it to update the plan and start work.

Rules from CLAUDE.md still apply: every third-party repo goes through the guard's review and is pinned to the reviewed commit, dependencies go in that repo's own environment, and nothing touches the live game or account without my OK for that run.

One exception, which I've decided on: game mods and packet capture are allowed. That covers Hachimi Edge, CarrotBlender (Global), CarrotJuicer and similar plugins. CarrotBlender is only distributed as a DLL on Discord with no public source. I accept that it can't be reviewed. I'll download it and the Global Hachimi plugin build myself, so don't try to fetch them. Record this exception in CLAUDE.md and make the guard allow it, scoped to those game-side files only. It is not a general bypass for repos.

Do this, in order, and report back after each step:

1. Read the pack. Update the M5–M10 plan with what changes, assuming packet data is available (09-milestone-impact.md is a starting point; correct it if the code says otherwise). Tell me if M8 should include Grand Live, since it's already on Global.
2. Guard-review and pin these: hzyhhzy/UmaAi (branches `grandMasters` and `UAF`), KevinPoteau/UmaGrandMaster, jalbarrang/torena-sim, akarindt/UmatoMusume, rockisch/umamusu-utils, SSHZ-ORG/hakuraku. Report anything harmful.
3. Packet state reader: once I've installed Hachimi Edge + CarrotBlender, look at the files it writes (expected: msgpack request/response captures like CarrotJuicer's). Build a reader that turns them into our turn state, event IDs and race traces (`race_scenario`, using Hakuraku's parser as reference). Keep screen reading as the fallback for when a game update breaks the hook.
4. M6: write an adapter from our turn state to UmaAi's `thisTurn.json` and back, then compare UmaAi's simulator against umasim and ours on the same turns. Report differences before tuning anything.
5. M5: add a master.mdb loader (follow hakuraku/rockisch patterns) and an event-outcome importer (UmatoMusume-style GameTora/Game8 data), keyed by the event IDs from packets. Cross-check race results against Torena Sim as well as Umalator.
6. M7: propose a way to run unattended with the PC locked (Android emulator + ADB, or `tscon … /dest:console`). Note that Hachimi on Global is Windows/Steam, so check which option still works with packet capture. Don't set it up until I pick one.
7. M9: plan Champions Meeting testing using Room Match Trainers Cup on the next CM course, validating the race sim against the packet race traces. Live runs need my OK each time.
