# Infirmary button looks

`golden-b-7711fcbd06e4-active.png`: a turn screen with the **active** Infirmary button (a condition to cure). The greyed-button
templates (`infirmary_off`, `infirmary_off_summer`) match its shape at 0.99, because matching is brightness-normalised;
their `max_mean` brightness cap (150; greyed 116-129, active 184.5 on dev) keeps them off it. Found by the replay gate
(M3 Task 11, 2026-11-13).
