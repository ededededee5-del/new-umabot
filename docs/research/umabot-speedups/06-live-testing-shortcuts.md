# Cutting live time

## Room Match → test Champions Meeting any time (M9)
- Room Match has been on Global since launch. A "Trainers Cup" custom mode lets you choose track, distance and racecourse freely (previously G1-only). Players enter 1–3 Umas; empty slots are filled by NPCs. No rewards. (GameWith)
- Unlock: get Team Trials team rank past E3 (Deltia's guide).
- Public lobbies are commonly set to mirror the upcoming CM race. (Game8 CM guide)
- Tournament example settings (Turf/Medium/Tokyo/Left/2400m/Advanced/Field size 9) show the customisation granularity. (start.gg Carat Clash rules)
- Plan: build M9 against a Trainers Cup room configured as the next CM course; record entry/race/result screens; run the race-sim comparison. Needs owner OK per live run.

## Independent Training → parent farming without bot coverage (M7/M8)
- Start from the final confirmation screen by switching the tab from Normal Career to Independent Training; it finishes after a set time (~50 min) even with the game closed; result log shows stats, races, hints, inheritance.
- Limits: can't switch back mid-run; no unique epithets; no first-clear trophies. Manual training is much stronger (Cygames).
- Plan: let the bot queue Independent Training for parent/spark runs in scenarios M8 doesn't fully cover.

## Unattended runs without keeping the PC unlocked (M7)
- Emulator + ADB: UAT-Global-Server runs on Android emulators in the background; Umaplay's ADB mode sends taps via platform-tools without taking the mouse. Note: one account can't be logged in on two devices at once; parallel runs need separate accounts.
- Windows: disconnect an RDP session with `tscon <session-id> /dest:console` so the desktop keeps rendering (standard RPA/test trick; reliability can degrade over long periods). Alternative: run inside an unlocked VM on a locked host.
- Plan: pick one, then run the 48-hour soak and overnight new-screen runs while the PC is locked.

## Daily real-race data
- Team Trials, daily races and Room Match all produce real races to compare against the sim (screen-recorded results; per-frame only via packets, which is not approved).

## Test account
- A separate free account removes carat risk from experiments and lets other bots be tried with less at stake. Whether Cygames' terms allow a second account was not checked.
