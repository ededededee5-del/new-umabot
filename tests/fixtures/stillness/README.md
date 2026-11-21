# Stillness fixtures

`kitasan-training-preview-thumbs.npy`: 16 consecutive 64x36 grey thumbnails (`watch.thumb`, int16), 0.25 s apart, of
Kitasan Black's training preview captured live 2026-11-13 (Speed selected, Junior Pre-Debut). Her idle animation keeps
the whole-frame difference at 1.9-7.0 forever, so the navigator never saw the screen as still and timed out; the rest of
the screen does not move.

`kitasan-training-preview-thumbs-016s.npy`: the same screen, 40 thumbnails about 0.16 s apart (close to the navigator's polling).

`career-end-rank-confetti-thumbs.npy`: 2 thumbnails, 42 s apart, of the career-end rank screen (S rank, Next button,
Career Profile panel) from soak 2026-11-21 run 5a72c43d. Confetti falls and the trainee idles for over a minute: the
two differ by 14.5 grey levels (29 % of cells moved), so neither still_diff nor STEADY_DIFF ever settles it. Its frame
is `tests/fixtures/screens/result/career-end-rank-confetti.png`.
