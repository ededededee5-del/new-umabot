# ADR 0005: Capture and input on Steam

- Status: accepted (M1, 2026-11-12)
- Context: Prompt §2 asks for ≥ 10 fps capture and input that doesn't steal the mouse. On Steam every blueprint moves the
  real cursor (blueprint analysis §1). The first build used `PrintWindow(PW_RENDERFULLCONTENT)` + SendInput with focus,
  covered-point and corner-failsafe checks, all verified live at 1920×1080 full-screen.
- Options:
  1. **Windows Graphics Capture** (`windows-capture` 2.0.1): GPU frame pool, works when the window is covered, high fps.
  2. PrintWindow: works covered and minimised, but slow (one GDI copy per frame).
  3. DXGI desktop duplication (`dxcam`): fast, but captures the screen, so a covering window shows up.
  - Input: SendInput (known working, needs foreground, moves the cursor); PostMessage (Unity often ignores it);
    `InjectSyntheticPointerInput` "AnchoredTouch" (no cursor, may raise the window for ~70 ms; MaaFramework says Unity
    windows work; untested here).
- Decision: Capture with WGC, PrintWindow as the fallback when WGC fails; measure fps and latency on the laptop in M1
  (target ≥ 10 fps, ≤ 100 ms per frame). Input with SendInput, only while the game is in front and the click point is
  the game's own (first-build checks kept). In M1, a time-boxed spike tries AnchoredTouch in-game; adopt it only if every
  click lands for a full career and the carat guard still sees the frame it clicks on.
- Consequences: The owner can't use the PC while the bot plays unless the spike succeeds. A daily runtime cap (10 h,
  changeable in the app) is on by default; soak tests switch it off when the owner starts one (owner, 2026-11-12). Moving the mouse pauses the bot (detected as cursor movement the bot didn't make).
- Result (M1, 2026-11-12): WGC measured 27–29.5 fps, frame age p50 31–47 ms, p95 ≤ 63 ms, bot RAM 122 MB. The
  AnchoredTouch spike was **rejected**: injected touch taps reached the game at most once in ~30 tries and moved the
  cursor anyway (`docs/milestones/r-m1-report.md`). SendInput with the game in front is the input method.
