# Event text pages, captured live 2026-11-13 (dev-m3 session, Kitasan Black's "Introducing Kitasan Black!" event)

Four groups of three still frames, one group per text page: `b0` before any tap, then `a1`, `a2`, `a3` after each
tap on the text box (the full 1920x1080 client: game view plus the PC side panel).

The `a2` → `a3` tap changed the page ("Skill Pts went up by 120" and a "+120 Skill Pts" pop-up), but the whole-frame
thumbnail difference was 1.45, under nav.still_diff (1.5), so `advance_event` reported "no effect". Still frames of
one page differ by up to 1.48 in the whole frame (breathing, blinking) but at most 1.34 inside the text box
(264, 790, 580, 160 in reference pixels), where the page changes measured 5.9-14.3.
