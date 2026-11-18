# Changelog

## 0.2.1 — 2026-11-18
- Drag any edge or corner to resize the window; it can now shrink to fit over the game's side panel
- Roster and Careers cards are solid panels: ratings and career counts sit on a dark backing and read on any picture
- Careers lists only real careers (no blank "Trainee" cards from tool runs), and their minutes stop at the bot's last move
- Watching: Activity says what the bot would do ("Would train Wit"), one frame is kept per kind of problem, and repeated log lines show as a count
- Back-to-back careers stop starting new careers once the day's play reaches the daily cap (10 h by default)
- The career loop resumes once after a stop it doesn't know (never after a misread, a carat or a safety stop), and a resume that lands on the opening scene or an end screen carries on
- A goal line with "fans" misread ("fars", "fan5") is still understood

## 0.2.0 — 2026-11-18
- A new look in the style of Real: the Umabot ▾ section menu, back and forward arrows, and a status dot (Playing, Watching, Paused, Stopped)
- The Overview is a live Dashboard: the trainee's picture, turn and goal, stats against their caps, energy, mood, skill points, songs, the last decision and why, and an estimate of the rating so far
- Activity, Log and Problems tabs under the Dashboard; Problems opens the frame the bot saved
- Careers and Roster pages with picture cards (pictures from GameTora, kept on your PC)
- Settings rebuilt: 11 themes plus your own colours, fonts, corner radius, window opacity, always on top, start with Windows, sounds and more
- Bot settings (the speed-ups, legacy borrowing, packet recording) are set in the app and never change config/umabot.yaml
- Hotkeys now show the bot's own keys

## 0.1.0 — 2026-11-12
- Desktop app: Home, Live run and Settings in the dark, Real-style look
- Custom themes, accent colours, picture and GIF backgrounds, and your own app icon
- Reads the game window directly, even with other windows on top
- Recognises 11 game screens and stops with a screenshot on anything unknown
- Carat guard: never confirms a dialog that would spend carats
