# ADR 0002: Never spend carats, free or paid

- Status: accepted (owner, 2026-11-12)
- Context: Prompt §3 and §10 allow free carats under a daily cap. The owner's rule is to never spend any carats. The
  game's confirm dialogs don't reliably show which carats (free or paid) a refill would use.
- Decision: No code path spends carats. Every commit-type click passes a carat guard that refuses the click when the
  frame shows a carat cost (icon template or the word "carat" by OCR, false positives preferred), cancels the dialog,
  saves the frame and pauses the bot. TP comes from natural regeneration and TP items only; alarm clocks and other
  items may be spent.
- Consequences: Prompt §10's "free-carat refills under a daily cap" is dropped. When TP and TP items run out, the meta
  loop waits for regeneration (or ends the session) instead of refilling.
