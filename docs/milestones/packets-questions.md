# Packets: open points for the owner and the PC session (2026-11-17)

## What was wrong

Every response in the 42 recorded runs was dropped ("response is not valid msgpack"). CarrotBlender sends a
response's ciphertext first, then its key, then its iv (qwcan/UmaLauncher `carrotjuicer.py` decrypts when the iv
arrives). Our decoder decrypted on arrival with the previous response's iv, so the first block was garbage. Requests
were fine. The raw datagrams were never stored, so the old recordings hold requests only: no response can be recovered
from them.

## For the PC session to check live (one short session, any Career turn)

1. `umabot packets listen --seconds 120` while playing a few turns. Expect `response` lines with
   `code=1 keys=chara_info,home_info,...` and `0 dropped` (at most one if listening started in the middle of a
   response).
2. `umabot packets turns <that folder>\packets.jsonl`: each line's turn, energy, mood, stats, skill points
   and training gains/failure should match the screen. If a field is missing or named differently on Global, the line
   says `turn state unreadable` and names it.
3. Optional: `packets.read_state: true` (with `packets.enabled: true`) in a scratch config logs one line per turn state
   in the run log beside the screen readers. It decides nothing.

## Open questions (assumptions made, carry on until answered)

- Bond key: UmaLauncher reads `evaluation_info_array[].training_partner_id`; honse-tracker's Global sample shows
  `target_id`. The parser accepts either. Live check: the `bonds` on a facility should match the bars on screen.
- Command ids beyond training (rest 701, outing type 3, infirmary, race) are skipped, not mapped: only training
  facilities become `PacketFacility`. Map them when a decision needs them.
- Grand Live performance types 1-5 are read as Dance, Passion, Vocal, Visual, Composure (UmaLauncher `GL_TOKEN_LIST`
  order: dance, passion, vocal, visual, mental). Live check against the training screen's performance icons.
- Using the packet turn for decisions (packets first, screen as fallback and cross-check via `cross_check`) is the next
  step and needs live verification first; nothing uses it yet.
