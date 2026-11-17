# UMAMUSUME: PRETTY DERBY — YOUTUBE GUIDE KNOWLEDGE BASE (Global, for the bot)

Companion to `UMAMUSUME_BOT_KNOWLEDGE_BASE.md`. Version: 2026-11-17.

**How this was built.** I ran about 70 YouTube searches (English, Japanese and Spanish) and cataloged **403 Umamusume guide, tutorial and explanation videos** (Part V). I then pulled and analyzed the full transcripts of **46 of the most useful ones**: the most-viewed and most-recent videos for every scenario, rating, parenting, skills, cards, PvP and auto-training. Parts A–M merge what those creators teach into rules and numbers a bot can act on.

- Everything here is paraphrased. Each section ends with its source videos so you can check details.
- Creator numbers are empirical and sometimes approximate. When they disagree with the exact data in the main knowledge base (master.mdb), trust the main file.
- Where creators disagree with each other, both views are given.

**Size note:** about 110 KB. Read Parts A–N fully. Part V is a reference list.

---

## PART A — HEADLINES THE BOT MUST KNOW (what changed vs. the main file)

1. **Grand Masters (scenario 5) is the next Global scenario.** Several English and Spanish creators expect it in **early December 2026**. CM23 (Pisces Cup) is billed as the "1st Grand Masters Champions Meeting". The guides were made on JP/KR/TW servers or are "prep" guides.
   - Caps: **Speed 1500 / Stamina 1400 / Power 1500 / Guts 1300 / Wit 1300**.
   - Typical results: an average run lands around **UF**, a strong run **UE**, and score-chasers push toward **UD**.
   - Treat Grand Masters as the main scenario the bot must master next (Part B).
2. **The scenario group card "Progenitors and Guides" (a.k.a. "Ancestors" / 祖にして導く者) arrives about 2–4 weeks after the scenario.** Plan two deck versions: one without it at launch, one with it after (B.7).
3. **Mejiro Ramonu (Wit SSR) launches with Grand Masters.** Creators call her the best Wit card for the Grand Masters and L'Arc eras and a must-pull. Her banner gets 120 free pulls (Part K).
4. **Evolution ("Evo") skills arrive around Global's 2nd anniversary.** At the end of a career, a trainee's innate/awakening skills can evolve if simple conditions are met (e.g. "≥ 800 Speed and own 2 Front-Runner skills"). The bot must check evo conditions before the final skill purchase (Part H.6).
5. **Auto mode ("Independent Training") exists on Global.** Creators find it makes parents as well as or better than most humans when set to **Stamina** focus (Part L). Useful as a baseline to beat.
6. **Upcoming PvP during the Grand Masters era** (Spanish guide, Malizh VT):
   - CM23 Nakayama Turf 2000 (medium)
   - CM24 long 3200
   - League of Heroes #1: Tokyo 2400 (medium)
   - CM25 mile 1600
   - League of Heroes #2: sprint
   - CM26 dirt mile 1600

Sources: Tb8mEJN3Sb0 (MrDrPancakes), Fiw_JGDWuwY (MaybeVoid), sM2ib4lNevE (Fungal), yfhDW4l2oPs (Malizh VT), 997JbV-DdfQ (JackieX), DAfmUwlpZN4 (TopCutTactics), ANnEeqv1f-Q (MrDrPancakes), KGu2IiZuzUg (Momen), gD44gy3vIjY (dragonslayerbond).

---

## PART B — GRAND MASTERS: COMPLETE PLAYBOOK (synthesized from 15 videos)

### B.1 Core loop

- From **turn 3**, almost every action gives **knowledge fragments**: training, rest, recreation (outings) and races. Failed trainings and infirmary visits are exceptions.
- **Eight fragments fill the knowledge board**, and the full board becomes a **Goddess Wisdom**. You activate it manually ("Obtain Wisdom" / the green button on the training screen). Activating it:
  - gives a strong **one-turn effect**,
  - **levels that goddess up by 1** (max Lv5, permanent passives),
  - and **clears the board**.
- **While a full board is held, no new fragments are collected.** Holding has an opportunity cost.
- Fragment variants: 3 colors (red, blue, yellow; one per goddess) × 6 types (Spd, Sta, Pow, Gut, Wit, SP).
- **Each fragment gives +1 to its stat** on any training that produces that stat.
  - Fragments merge pairwise into crystals: +2 if both halves are the same color, **+3 if they differ**. Then bigger crystals form, and the bonuses stack.
  - A full SP tree gives about **+18 to +30 SP per training click** (Fungal saw +28/click).
  - Example board (MrDrPancakes): +10 SP, +8 Sta and +6 Spd on every matching training.
- **Double fragments (×2, identical pair):**
  - **Always** from rainbow (friendship) training on any facility except Wit, and always from **objective (goal) races** — the debut counts.
  - **Sometimes** from Wit rainbows, rests, outings and optional races.
  - Typical board completion takes **5–6 turns**. Slowest is 8 (one fragment per turn). Fastest is about 3 (doubles every turn plus a bonus fragment from the scenario card).

### B.2 Which goddess you get — deterministic rule

- Board slots are numbered 1–8 (bottom row). Merges are **left-dominant**: the left input's color and type become the crystal's.
- **Only the colors of fragments #1 and #5 can become the Wisdom.**
  - If #1 and #5 match → that goddess, guaranteed.
  - If they differ → count the bottom-row fragments of those two colors; the majority wins; a tie is a 50/50 coin flip.
  - A third color can **never** win, even if it is the most common.
- **Bot rule:** treat fragment #1 as "intent". Choose actions that put the wanted color into #5, or that tip the majority. **Never take a much weaker training just to force a color.** Stats matter more than which goddess you get (MrDrPancakes, MaybeVoid).
- **Watch random race fragments.** Race fragments have random colors and can land in slot #1 or #5, deciding the Wisdom for you.

### B.3 The three goddesses

| | One-turn Wisdom effect | Permanent passive per level (L1→L5) | Training bonus (all goddesses) |
|---|---|---|---|
| **Red — Darley Arabian** | **+50 energy, mood → Great, every facility acts as above Lv5 ("Lv6"), +35% race bonus** for that turn | Energy-cost reduction 10/15/18/20/23% | 5/8/11/13/15% |
| **Blue — Godolphin Barb** | **Every support on the chosen facility gives a skill hint** (+bond, +SP, small stats); more after-training friend/group events | Hint rate +20→35%, after-training event chance +20→35 | 5/8/11/13/15% |
| **Yellow — Byerley Turk** | **Every card on the chosen facility trains in friendship (rainbow)**, regardless of bond, card type or facility | Support-event stat effect +10→25%, chain-event chance up | 5/8/11/13/15% |

- **Level goddesses evenly.** Level 1 gives the largest training-bonus jump (+5%), and later levels have diminishing returns. Lv1/1/1 = 15%, the same as a single goddess at Lv5.
- Creators disagree on which goddess is best:
  - **Most say Red.** Energy + mood + Lv6 facilities + race bonus.
  - **Blue is strongest early.** It builds bond fast and gives free hints (Junior-year priority).
  - **Yellow is the summer/stack bomb.** Fungal saw +100 on a single stat with 3–5 cards.
  - One creator (Luminliztra) prefers Yellow/Red over Blue except when you need skills.

### B.4 Year-end races and the finale

- **Junior "GUR"** (late Dec), **Classic WBC**, **Senior SWBC**, run after the late-December action. Then **5 extra training turns** and the **Grand Masters final** (replaces the URA finale). There are no URA races in this scenario.
- The races are easy with normal stats. **Losing one does not end the career, but you lose its rewards.** One guide says losing any year-end race forfeits the final, so use Alarm Clocks.
- Watch the distance: a medium-aptitude trainee can roll 2400 m, and Mile-weak trainees can be forced onto a Mile year-end race. Fix with extra early races in the right distance or with pink sparks (Victoria Frontier).
- Base win rewards and the value of Red's +35% race bonus (MaybeVoid, with 0 deck race bonus):

| Race | Base win | With Red Wisdom | Goddess bonus if her level ≥ year (Red / Blue / Yellow) |
|---|---|---|---|
| Junior GUR | +10 all, +50 SP | +13 all, +67 SP | +20 SP / 1 strategy hint / +10 to 1 random stat |
| Classic WBC | +15 all, +60 SP | +20 all, +81 SP | +30 SP / 2 hints / +10 to 2 random stats |
| Senior SWBC | +20 all, +70 SP | +27 all, +94 SP | +45 SP / 3 hints / +10 to 3 random stats |
| Grand Masters final | +20 all, +80 SP | +27 all, +108 SP | — |

- **Red timing rules:**
  - Activate Red on the **late-December training turn** of Classic and Senior. Its race bonus then carries into the WBC/SWBC. You cannot activate it on the year-end race's pre-race screen.
  - **For the final, activate Red on the race screen itself** after the 5 training turns. Using it on the last training turn does *not* carry the bonus into the final.
  - Skipping Red for the Junior GUR is fine (smallest reward).
  - Deck race bonus stacks with Red: JP players with 50–60% deck race bonus plus Red got roughly +50–60 per stat and big SP per year-end race (The Rookie Trainer). Victoria Frontier logged +175 SP from one race and "+40 stats across the board" with Red.
- **Final-turn goddess skill pick (one turn before the final):**
  - Pick one goddess. Level ≥ 4 → her gold skill hint. Level 5 → gold + white. Below 4 → white only. If two goddesses are ≥ 4, choose between their two golds.
  - **Total goddess levels ≥ 12 → the hint is Lv3** (cheaper).
  - Golds: Red "Wisdom of the Sun" (mid-race speed while competing — most creators' pick), Blue "Wisdom of the Sea" (early acceleration/positioning, front-runner leaning), Yellow "Wisdom of the Earth" (speed partway through the late race).
  - **All three goddesses ≥ Lv3 → "Firm Course Menace" hint.** **Win all three year-end races → "In Body and Mind" hint.** One run got +60 SP for having all three at Lv3.

### B.5 Wisdom routes (about 12 Wisdoms per run)

- **JP route:**
  - Junior: about 3 Wisdoms (Blue first, then Yellow, then whatever lands).
  - Classic: about 4 (early Blue, Yellow for summer, **Red on the WBC turn**, one free).
  - Senior: about 4 (Yellow for summer, **Red on the SWBC turn**, top up so all three goddesses reach Lv3).
  - Then build one more **Red for the final** during the 5 post-SWBC turns.
- **TW "3-4-4-1" route (Lehan):**
  - Force **Blue first** (bond is worth a slightly weaker turn) and take a second Blue if it's easy.
  - Use Yellow about 3 times, on turns where it turns a 0-rainbow facility into 2+ rainbows (don't hoard it for summer).
  - Red at the WBC, the SWBC and the final.
- **JP pega channel rotation:** Blue before the Junior debut if possible, **Red for every late December**, Yellow in summer camps or mid/late game when facilities are high level, all goddesses to Lv1 early and Lv3 by the end.
- Without the scenario card, expect about **9–11 Wisdoms**. Get all three goddesses to Lv3 first, then push one to Lv4 for its gold. Red usually ends highest, so decide early which second goddess also reaches Lv4.

### B.6 Holding rules and common mistakes

- **Default: use the Wisdom as soon as the board fills.** Each held turn delays the next board and the goddess level.
- Hold for at most 1–2 turns, and only when:
  - summer camp is a few turns away (JP), or
  - Blue: waiting turns a 1-rainbow facility into a 2-rainbow one, or
  - Yellow: waiting turns a no-rainbow side facility into a 2+ stack, or
  - Red: until energy drops below 50 (Lehan), or
  - the current board's crystal bonuses are huge (e.g. a near-full SP tree in Senior summer — Fungal held it for several turns).
- Don't hold early in the run at all (KotaUnlocks).
- **Mistakes to avoid:**
  1. Weak trainings just to force a color.
  2. Sitting on a full board without a reason.
  3. **Entering an objective race with 7–8 fragments.** You lose one or both of the guaranteed double. Arrive with ≤ 6 (look 2–3 turns ahead). The JP trick is to pop the Wisdom about 2 turns before an objective race, so the race's double fragments seed a fresh board.
  4. Reaching the WBC or SWBC without Red ready.
  5. Stacking one goddess.

### B.7 Decks

- Stat caps and SP: Speed caps at 1500 (easier than Grand Concert's 1600). Stamina is much easier than in Grand Concert, and SP income is higher. Target **about 3,300–3,500 SP earned per run** (Fungal ended at 3,333 and says ~3,500 is a good target).
- **Speed training gives only +3 base Power here** (vs +6 in URA), so Power runs short. Bring Power sparks, and add a Power card in the flex slot if needed.
- Race-bonus target: about **34%** (JP guide). Higher is better for the year-end races.
- **With the scenario card (after it arrives):**
  - Default: 2 Speed + 2 Wit + 1 flex + **Progenitors and Guides** ("2-1-2-1" style).
  - With MLB Ramonu and Wit sparks: 2 Speed + 1 Wit (Ramonu) + 2 flex + scenario card.
  - Medium/Long: Kitasan Black + Maruzensky (Speed), Mejiro Ramonu + Fine Motion (Wit), Super Creek (Stamina), scenario card. Alternatives: Narita Brian, Sakura Laurel.
  - Mile/Sprint: Kitasan Black + Maruzensky, Ramonu, 2 Guts (K.S. Miracle, Haru Urara). Alternatives: Ikuno Dictus, Twin Turbo, Sakura Bakushin O.
  - Budget SRs:
    - Speed: Sweep Tosho, Vodka, Eishin Flash, El Condor Pasa.
    - Wit: Daiwa Scarlet, Marvelous Sunday, Matikanefukukitaru, Agnes Tachyon.
    - Stamina: Mayano Top Gun, Manhattan Cafe.
    - Guts: Oguri Cap, Sirius Symboli, Admire Vega.
    - If Speed falls short across runs, add a third Speed card.
- **Before the scenario card:** 2 Speed + 2 Wit + 2 distance cards (e.g. Kitasan, Maruzensky, Ramonu, Fine Motion, Super Creek, Yaeno Muteki for medium; K.S. Miracle, Urara for guts). Older group cards (Heirs to the Throne, Team Sirius) still work. Team Sirius is less good because the scenario already needs many outings.
- **Guts builds are strong:** 2 Wit (or Throne) + 2–3 Guts + 1–2 Speed. Strong accounts use 2-2-2.
- **Progenitors and Guides** (the scenario group card):
  - It gives extra fragments and lets you choose a fragment color in its event. It triggers a **"Passion Zone"** state in which its trainings rainbow and give double fragments, and it has strong skill events.
  - LB matters: 3LB–MLB is wanted. 0–2LB still works but loses training effectiveness and skills.
  - Owning a copy frees your friend slot for another card. Opinions on pulling for it are split: most say borrow it, and some suggest about 200 pulls only if Ramonu and other priorities are covered (Luminliztra).
- **Trainee choice:** almost any trainee works. Speed+Power or Speed+Wit growth is ideal, and Guts growth is fine because Guts and Stamina are easy here.
  - Trainees with many objective races get more forced double fragments, which is good for speed but bad for color control.
  - Check that sparks, deck and growth line up (Victoria Frontier): e.g. Vivlos (Spd/Pow/Wit +10) easily reaches roughly 1200/600/1200/600/1200.
- **Mood effect conversion:** every 5 Mood Effect ≈ 1% Training Effectiveness at Great mood. In Grand Masters many trainings rainbow, so mood-effect cards are better than they look (The Rookie Trainer).
- **Stat-fragment steering (JP pega):** the fragment *type* matters, not only the color.
  - If Stamina is lagging, fill the board with Stamina fragments and click Power rainbows (Power training also gives Stamina), so the board bonus adds Stamina.
  - With rotation slack, deliberately "hold" a Wit-heavy or SP-heavy board while clicking that training.

### B.8 Grand Masters decision algorithm for the bot

```
each turn:
  board = fragments[1..8], held_wisdom?, goddess_levels{R,B,Y}
  if held_wisdom:
      if (turn is late-Dec Classic/Senior) and wisdom==RED: activate now (before training)
      elif wisdom==RED and race_screen_of_GM_final: activate on race screen
      elif hold_reason(): keep at most 2 turns
      else: activate now (Blue → on the facility with most cards; Yellow → facility with the most cards
            or highest base; Red → best facility, ideally when energy < 50)
  for each action a:
      V(a) = stat_value(a) + SP_value(a)
           + fragment_value(a)        # ~2-3 stat-equivalents per fragment, x2 if double
           + color_value(a)           # value of moving toward the wanted color (Red before late-Dec; Blue early)
           - overflow_penalty(a)      # fragments lost because the board is full
           - slot1_5_risk(a)          # an unwanted color entering slot 1 or 5
  constraints: arrive at objective/year-end races with <=6 fragments; Red ready for WBC/SWBC/final;
               all goddesses >=1 early, >=3 by end; one goddess to 4 for its gold (usually Red); total >=12.
```

Sources: Tb8mEJN3Sb0, Fiw_JGDWuwY, sM2ib4lNevE, I2uhJMhN5wM, CHU3cKWkvSE, BoFfm9dFdVc, WdGHhmfcnAc, l5cM6YGe9_U, yfhDW4l2oPs, 4V2-Mc_poIk, 1XlLEQWMkMI, QQk2Hi5Pc6c (ぺが, JP), y1UWao_MWFY (ぺが, JP), RUy6ab4lX5k, z8VOcLyvbvw, 45PTL737JpA.

---

## PART C — GRAND CONCERT: EXTRA RULES FROM CREATORS

- **Value of a token (coin):**
  - About **2 coins ≈ 1 stat** through lessons, and **lessons are cheaper earlier in the run**. Rainbow trainings (which give 2 token types) are therefore worth much more than races.
  - **The race button is the worst button in this scenario** apart from objectives (DorDyl). A normal training is worth about 30–40 coins, and a rainbow about double that.
- **Token odds:** the main token drops about 60–66% of the time, the secondary about 30–33%, the rest about 10%. Friendship training gives two types. Light Hello's event gives +20 of your lowest token type 45% of the time after her first click.
- **Techniques (lessons):**
  - Hint lessons cost 15/25/30–35 coins for Lv1/2/3. Late in the run a cheap 15-coin hint can be the cheapest way to reach the next song.
  - **Energy lessons** cost 25/30/35 coins for +20/30/40 energy. Use them from Year 2 to cover energy-heavy Speed/Stamina turns instead of resting. Save one for a surprise 3-Speed rainbow (DorDyl).
  - Late Surgers have good hint pools since the July 1 patch.
- **Song priorities:**
  - **Friendship-bonus songs first.** The friendship bonus multiplies every rainbow, and the stat songs don't scale with training. Targets: **≥ 10% friendship song bonus by the end of Junior, ≥ 35% by Senior** (MrDrPancakes; up to 45–55% when lucky). If Junior ends with **no** friendship song, restart.
  - SP-bonus songs (Run for Our Dream / Grow Up and Shine) are important but not run-ending if late.
  - In Senior, wait for the friendship/training-effectiveness songs.
- **Token management:**
  - **Guts tokens are the hardest to get** (decks rarely include Guts cards). Save them for songs and pay technique costs with other tokens.
  - Keep track of which token types you're short on for the next song.
  - Spending Dance (Speed) tokens once Speed ≥ 1200 is inefficient.
- **Lesson-count tricks:**
  - Never start learning lessons if you can't reach the next song selection before the concert, because the lesson counter resets at each concert.
  - Buying a song *after* a concert (song held over) counts as one lesson toward the next pattern, which saves coins.
  - Buy about 5 songs before the first concert if possible. Hit 3+ songs before every concert for Great Success (+10 all stats).
- **Bond plan:**
  - Junior year: rush bonds. MrDrPancakes' rule: if a facility has 3 not-yet-orange bonds, take it.
  - DorDyl's alternative: focus one key card's bond plus Light Hello early.
  - Don't chase a lone Light Hello over a multi-bond facility; rainbows always give tokens too.
  - The New Year event gives a free +44 energy at the end of Year 1.
- **Pacing targets for a UF-capable Mile build** (MrDrPancakes; endpoint max Speed / 1200 Power / 1200 Wit):

| Checkpoint | Speed | Wit | Power |
|---|---|---|---|
| End of Junior | ≈ 350–400+ | ≈ 250–300+ | — |
| Classic summer | 600+ | ≈ 450–500 | — |
| End of Classic | 900+ | ≈ 600 | ≈ 600 |
| Senior summer start | ≈ 1200 | ≈ 800 | ≈ 800 |
| End | 1500–1600 | 1200+ | 1200+ |

  - Behind pace usually means not enough energy, so click more Wit.
- **Effective Speed:** 1600 displayed Speed acts like about 1400 in races. Don't stress about the cap. A 1347-Speed trainee still won a CM (Victoria Frontier).
- **Speed growth vs deck:** 0% Speed growth → 3 Speed cards. 10% → 2–3. 20% → 2 (TopCutTactics, JackieX). Medium/Long CMs: 2 Speed + 1 Stamina (Super Creek) + 2 Wit + Light Hello.
- **When to restart a run ("glue"):** only (a) in Junior when you can't get 3 songs, or (b) in Senior when friendship songs never came. Otherwise finish the run.

Sources: tkPmZLgA6sc (JackieX), Jl87u31Loz8 (Victoria Frontier), P0gRK14KemI (TopCutTactics), Rgrwkf8fjSQ (DorDyl), JxslvCLERug & wKzW3gIb8Qo (MrDrPancakes).

---

## PART D — TRACKBLAZER: EXTRA RULES FROM CREATORS

- **What a race is worth:**
  - A **win = 100 coins ≈ 40–47 stats** of shop items (e.g. Manuals: +7 per 15 coins), plus about 15 stats and about 50 SP from the race itself, plus epithet progress and rival hints.
  - Rule of thumb: **G2/G3 ≈ 50 stats, G1 ≈ 60 stats** (more with epithets). Skipping the Satsuki Sho can cost about 140 stats including the Classic epithet set (Victoria Frontier).
- **Train-vs-race thresholds:**
  - Skip a non-G1 race when the training is worth **> 40–43 stats** (DorDyl), or **≥ 80 stats including items** (mintyfreshbreath442).
  - Skip a G1 only if the training is overwhelmingly stronger (about 100+) and the epithet isn't at stake.
- **Race count:** **30–40 races per run.** About 34–37 is normal for a trainee that runs Mile, Medium and Long, and 40–41 is a strong run.
- **Race bonus:** aim for **50%** (65% with many MLB cards), but don't build a deck that is only race bonus (JackieX).
- **Aptitudes:** **Mile matters a lot** (many Junior/G2/G3 races and the Mile epithet set). Get at least B in any distance whose epithet set you'll run, ideally A. One Mile spark gets C→B, and 4+ sparks get C→A.
- **Consecutive races:**
  - 4 in a row (or racing at 0 energy) risks mood down, Skin Outbreak or **−30 stats** (−10 on three stats).
  - Normal cap is 3 in a row, except at year end. The year-end chain of four or five G1s is worth it even with the penalty, because each gives stats and lots of SP.
  - Keep cure and mood items for this.
- **Alarm Clocks:** spend them on G1s and Classic-year epithet races. Losing an early G3 isn't run-ending. After clocks run out, retries cost 10 carats.
- **Shop priorities:**
  - Stat books: Manuals (+7) and Scrolls (+15). Notepads only with spare coins. Stop buying a stat once you're about to pass 1200 (or to avoid overshooting Stamina).
  - Energy items enable off-turn training, summer stacking and avoiding race penalties. Trick: a +20 energy item lets you click a 25%-failure Wit training *and* keeps enough energy for two more races.
  - Megaphones: buy only the **60%** and **40%**. **Keep two 60% megaphones for the two summer camps**; use extras freely.
  - Don't overbuy Ankle Weights (easy to waste). Buy Grilled Carrots (bond) until every card rainbows.
  - **Save the Master (gold) Cleat Hammer for the Twinkle Star Climax races.**
  - **Check the trainings before buying items** — the turn's training might need a specific item (MrDrPancakes).
- **Epithets:** the G1 schedule plus its epithet sets is worth about **200 stats per run**. Plan the G1 agenda at career start, and if a big training replaces a set race, re-plan around the lost epithet.

Sources: o-pNZkQu5X0 (Victoria Frontier), OOlylL_ywLs (JackieX), ZQNmEeQuMnQ (mintyfreshbreath442), JgK6WGpZ_o4 (DorDyl), DeHtITvj_ZQ (MrDrPancakes).

---

## PART E — UNITY CUP (post-July 2026): THE WIT-MAXX STRATEGY

- **Unity's Wit cap is 1800.** With gains halved past 1200, you need about 1200 raw Wit over the cap, so run **all-Wit decks (up to 6 Wit cards)** for rating. dragonslayerbond hit **UF3** this way and believes it beats Guts builds for rating, but not for PvP strength.
- Targets: **400–500 Wit by the end of Year 1 and 1200 by the end of Year 2**, then push toward 1800. Speed reaches about 1200 on its own via Wit training's Speed side-gain plus Speed growth.
- **Never rest.** Train Wit even at full energy, since Wit restores energy. Rainbow every card by the end of Year 1. Higher team rank means higher facility levels.
- **Team Trials caveat:** an 1800-Wit, 1200-Speed UE that finishes 9th scores badly in Team Trials. Don't use these as TT runners (TopCutTactics).

Sources: Cvys6YnN-rM (dragonslayerbond), Vk17a6WAvq4 (TopCutTactics).

---

## PART F — UNIVERSAL CAREER SKILLS

### F.1 Energy without resting (Static Nexus, "Resting is RUINING your runs")

- Rest is random: +30/+50/+70. Summer camp rest is fixed at +50 (with mood). Recreation has 3 random outcomes, and the shrine visit gives +10 to +30.
- **Wit training gives +5 energy** plus more on Wit rainbows with cards that have Wit Friendship Recovery. Prefer a Wit click or a race over resting when the failure rate is entering the "dark" zone. The creator rests only 5–6 times per career.
- Pre-debut: build your best friendship-bonus cards to 80 bond first (the strongest multiplier).

### F.2 Most common mistakes (MrDrPancakes' analysis of viewer runs)

1. Not using items when needed.
2. Snowballing Wit too late — take Wit early when it's close.
3. Buying shop items before checking the trainings.
4. Under-valuing bonds: **3 bonds on one facility = take it.**
5. Being too rigid: sometimes skip races to train, sometimes race when trainings are bad.
6. Unbalanced stats: use summer camp to fix the lagging stat.
7. Spending carats on new trainees instead of support cards while the deck is weak.

### F.3 Stat spread by distance and style (Static Nexus)

| Distance | Speed | Stamina | Power | Wit |
|---|---|---|---|---|
| Sprint | max | low | second priority for Front (800–1200) | 300 base Front / 400–500 others |
| Mile | max | low | — | same as Sprint (when objectives are Sprint+Mile) |
| Mile+Medium objectives | — | ≥ 500 for all styles | base drops from 800 to 600 | — |

- If you can't hit the numbers, keep the proportions.
- **Wit floors:** about 300 for Front and 400+ for Pace/Late. Wit reduces late starts, bad lane picks and getting boxed in.

### F.4 Creator rating-rank consensus (Global, late 2026)

- Typical outcomes by scenario:
  - URA: B+→A for new players.
  - Unity: A+ average.
  - Trackblazer: S average, SS good, UG with high-rolls.
  - Grand Concert: SS–UG average, UF for strong accounts.
  - Grand Masters (expected): UF average, UE high.
- **First UF in Grand Concert (MrDrPancakes):** trainee with Speed growth plus Power or Wit growth; final stats max Speed + 1200 Power (or 1200 Wit, then higher Stamina/Guts). Very low Stamina or Guts hurts the rating.

Sources: vMzn2j1E56Y, DeHtITvj_ZQ, wKzW3gIb8Qo, Za0mQ1bT2I8, JxslvCLERug.

---

## PART G — PARENTS, SPARKS, AFFINITY (exact-ish numbers from creators)

- **Blue spark star odds by the parent's final stat (per stat chosen):**

| Final stat value | 1★ | 2★ | 3★ |
|---|---|---|---|
| < 600 | 90% | 10% | 0% |
| 600–1099 | 50% | 45% | 5% |
| ≥ 1100 | 20% | 70% | 10% |

  - Each stat has about a 20% chance of being the one that sparks.
  - **So for parent farming, push the target stat to ≥ 600, ideally ≥ 1100.**
- **Blue spark start bonus:** 1★ = +5, 2★ = +12, 3★ = +21. A "9★ legacy" is a 3★ parent with two 3★ grandparents in the same stat, and two 9★ legacies give **+126** before training. Higher-rank veterans get better star odds (SS+ improves 2★/3★ odds).
- **Pink sparks:**
  - About a 25% chance to roll each of the trainee's A-aptitudes as her pink spark, and about 20% for an A-affinity spark.
  - Avoid raising unwanted aptitudes to A in parents, so the pink pool stays clean.
  - **Aptitudes can't be raised to S at career start** — only at inheritance events.
- **White sparks:**
  - Each learned normal skill and each G1 win has about a **20%** chance to become a white spark.
  - ◎ ("double circle") skills: about 25%. A gold skill has about **40%** to generate its white version.
  - Skills shared across the lineage roll more often (e.g. about 20% → 35% for a skill every ancestor has).
- **Affinity:**
  - Thresholds: △ < 51, ○ 51–150, ◎ ≥ 151.
  - Shared G1 wins across the lineage add affinity (about 3 points each since a 2026 patch). Stats, skills and aptitudes add nothing.
  - **Build parent loops of 4 trainees** that share a strategy and overlapping distance aptitudes, run the same G1 calendar, and reach ◎ together.
  - Higher affinity → more consistent inspirations. That matters because in Grand Concert a whole run can hinge on Junior-year inspirations.
- **Scenario for parent farming:**
  - Grand Concert (highest stats/SP; about 3,700 SP seen) and Grand Masters are best.
  - URA if you want Racing-Spirit sparks. Unity for Spirit/Ignited skills.
  - Momen advises against Trackblazer for parents.
- **Independent (auto) training for parents:** see Part L.

Sources: jPA4KWXLbt8 (Static Nexus), yav8icoe5EA (rae), KGu2IiZuzUg (Momen), gD44gy3vIjY (dragonslayerbond), 997JbV-DdfQ (JackieX).

---

## PART H — SKILLS: WHAT CREATORS SAY IS WORTH BUYING

1. **Gold vs white:** golds are about **3.6× stronger** than their whites but cost about 2×. When the skill is needed, golds are the better buy. Recovery rule of thumb: **gold recovery ≈ 200 Stamina, white ≈ 60** (recovery scales with max HP).
2. **Recovery timing is everything.** Recovery must fire **before the late race (last third)** to help the spurt. Examples:
   - Downhill-triggered recoveries are reliable when the course's downhill is before the late race.
   - Corner-triggered "Swinging Maestro" is consistent (it fires on the first eligible corner).
   - Some recoveries fire too early or too late and are near-worthless on certain courses (Victoria Frontier).
   - **Bot rule:** evaluate recovery skills per course using the skill condition (main file D8) against the course geometry (main file D13).
3. **Acceleration has diminishing returns.**
   - One 0.4 m/s² acceleration skill (2 s base duration) on a 1600 m race gains about 9.5 m (≈ 3.8 lengths).
   - A second adds about 6 m (≈ 63% of the first). Late-race uphills make acceleration skills more valuable (LateSpurt).
4. **Green (passive) skills:**
   - ○ = +40 to its stat. The ◎ upgrade adds +20 (total +60).
   - Restraint-type (Wit) = +60 directly.
   - **Never buy Lucky Seven** (1-in-9 gamble).
   - Cheap greens are good final-SP filler and help position (TopCutTactics).
5. **Don't buy** most field-of-view skills, or the Grand Concert built-in gold, for CM aces. Buy recoveries only if needed to survive the race. Guaranteed-timing skills (e.g. one that always fires at 200 m remaining) are reliable picks.
6. **Evo skills:** most evo conditions are easy (stat ≥ 800 in one stat plus owning 2 skills of a type, fans, wins, etc.). After the final skill purchase you choose between the original and the evolved version. Usually take the evo.
   - Examples: Killer Tunes → 0.45 version; Rising Dragon → "Bulk Up and Away" 0.45; Breath of Fresh Air gains target speed; Fierce Feet gains 0.5 acceleration.
   - **Bot rule:** before the final knapsack, add the evo conditions as constraints/bonuses (e.g. buy a second Front skill if it unlocks a strong evo).
   - SP gain matters even more because many trainees want two golds.

Sources: HblegRha7Ys (Victoria Frontier), 3nLckW9uP_U (TopCutTactics), 7qNujQ7DMZY (LateSpurt), ANnEeqv1f-Q (MrDrPancakes).

---

## PART I — TEAM TRIALS (how to always hold Class 6)

- 15 decent runners (SS to low UG) hold Class 6. The gap between holding Class 6 and bouncing to 5 is about 6,000 carats/year. Team Trials gives about 20,000 carats/year total plus 7,500 friend points weekly.
- **Opponent choice:** score multiplier ≈ opponent rating ÷ (own rating + 200,000 − opponent rating), so pick the highest-rated opponent you can beat. The bottom option can cost about 9% of the score.
- **Points:**
  - Placement: 1st 10,000, decreasing.
  - +5,000 for a podium finish. +4,000 if all your runners finish top 5.
  - **Each gold skill proc +1,200** (the biggest controllable source; up to about 8 golds ≈ 10,000).
  - Unique skill proc about 2,500 (level-dependent).
  - Beating the course target time by up to 2 s gives bonus points. A team mixing Pace/Late/End can earn more of this than three of the same style.
  - Rushed: −500 plus −100 per extra 0.1 s.
- **Concentration** is the best Team Trials skill (always-procs gold, helps the target-time bonus).
- **Runner choice:** don't submit high-rating but slow Unity Wit-max runners. Placement points outweigh their extra gold procs.

Source: Vk17a6WAvq4 (TopCutTactics).

---

## PART J — CHAMPIONS MEETING / LEAGUE OF HEROES NOTES

**CM22 Aquarius — Dirt Mile 1600, soft ground (JackieX):**
- Dirt ≈ −100 effective Power. Soft ground costs +2% HP per second.
- There is a 200 m downhill (downhill skills worth it) and a 501 m final straight (good for dueling and back-liners).
- An uphill near the 1100 m mark lands right at the late-race start, so acceleration skills are more valuable.
- Targets: max Speed, about 600–700 Stamina, Power ≥ 1000–1100.

**CM23 Pisces — Nakayama Turf 2000 (JackieX, UmaTactics Pro.):**
- Final straight is only about 300 m, with an uphill at about 200 m remaining. **Front and Pace runners are strongly favored.** Power ≥ 1200 helps.
- Main acceleration point is the start of the final corner (about 1300 m). Position keep ends at about 800 m, so mid-race skills on the hill matter.
- Stamina: the course baseline +50 to cover debuffs.
- Top picks: **Christmas Oguri Cap** (Festive Miracle) and **New Year Kitasan Black** (her unique works because 600+ m remain at the late-race start). Also strong: the new Seiun Sky front-runner (Angling × Scheming carries over), Fuji Kiseki, Valentine Mihono Bourbon.
- Parents: Power + Stamina sparks. Useful white skills: Groundwork, Head-on (Pace acceleration), Steady Gate.

**League of Heroes #1 — Tokyo 2400 (UmaTactics Pro.):**
- 400 m opening straight, position keep ends at 1000 m, 520 m final straight.
- Speed and "Medium" skills are essential. Use one Pace/Late runner per team for firepower.
- Gate 1 or 12: break position-keep mode (PDM) with an early skill or item.

**Upcoming (Grand Masters era):** CM24 long 3200 m, CM25 Mile 1600, CM26 Dirt Mile 1600, League of Heroes #2 sprint.

**General:**
- Stat recommendations in guides are targets, not requirements.
- Build CM aces in the scenario with the best caps for the needed stats. Debuffers go in the scenario with the highest Wit cap, to push skill activation from about 95% to 97% (MooMooCows).

Sources: jOC4YBxj2DY, 997JbV-DdfQ (JackieX), 1XlLEQWMkMI, L9pLEF88QWA (UmaTactics Pro.), z8VOcLyvbvw (MooMooCows).

---

## PART K — SUPPORT CARDS: WHAT CREATORS SAY (late 2026)

- **Mejiro Ramonu (Wit SSR, Grand Masters launch):**
  - About 20% Training Effectiveness, scaling with how many Speed skills you own; buy cheap Speed skills early to max it.
  - Fine-Motion-level friendship bonus, SP bonus, very good Mile/Medium hint pool. **MLB raises hint level to 4** (max discount).
  - Her chain event ends in a gold mid-race Speed skill (+0.35 for about 2.4 s).
  - Pulling advice: **wait for the 120 free pulls** first. Plan about 400 pulls for MLB (about a 58% chance; 600 for near-certainty). The expected rate is about 1 copy per 133 pulls.
- **Kitasan Black (Speed SSR):** 120 specialty priority, Professor of Curvature. Still a top Speed card (borrow it if you lack it).
- **Super Creek (Stamina SSR):** best long-lived Stamina card, carries Swinging Maestro (best widely available gold recovery). Creators expect her to stay meta the longest.
- **El Condor Pasa (Speed, GM era):** 25% Training Effectiveness — creators rate her output near Maruzensky.
- **Light Hello:** essential in Grand Concert, near-useless outside it (MooMooCows, TopCutTactics).
- **Mr. C.B.:** Daring Strike plus SP bonus; End Closers love her.
- **Twin Turbo (Guts/Speed):** +1 acceleration for straight-heavy sprints.
- **Haru Urara (Guts):** staple filler for Guts-maxing decks.
- **Fine Motion (Wit):** still useful when one Wit card is enough.
- **Niche "gold-skill" cards** are worth keeping for specific CMs (Unrestrained, Keen Eye for debuffers, On Your Left, No Stopping Me) (MooMooCows).
- **SP Bonus is increasingly valuable** on new cards. 2 SP per click (Unstoppable, Ramonu) is strong in every scenario.
- **Independent Training card picks:** high-LB cards matter more in auto mode.
  - Matikanefukukitaru (Speed) adds about 30–40 Stamina vs other Speed cards.
  - Anniversary Silence Suzuka was the best Stamina card in auto tests, ahead of Super Creek.
  - Use about 4 Stamina cards; 5 tanks the other stats.

Sources: DAfmUwlpZN4, cKIVruWUvTM (TopCutTactics), RUy6ab4lX5k (The Rookie Trainer), z8VOcLyvbvw (MooMooCows), chCqoD81-Cs, Mhx6DSQT8-g (JackieX), gD44gy3vIjY.

---

## PART L — INDEPENDENT TRAINING (auto mode) — relevant to the bot as a baseline

- Settings: **use "Stamina" focus about 90% of the time**. Use "Balanced" only if Stamina is overcapped. **Never use "Sprint"** — it lowers Stamina, and Stamina is the stat parents most often miss at the 600/1100 spark thresholds.
- The skill-priority list works: if you prioritize Groundwork and a card's event offers it, the auto mode takes it.
- About 50 minutes per career in fewer than 10 clicks. One tester's auto run took 87 Speed from events alone.
- High-LB cards matter more in auto mode. Running every G1 (high race bonus) is advised.
- Grand Concert is the best auto-farm scenario (3,700 SP observed). Avoid Trackblazer for auto runs.
- **Bot implication:** benchmark UmaBot against Independent Training on the same deck and parents. Your bot should beat it on rating by a clear margin (≥ +1,000). If it doesn't, the policy is worse than Cygames' default AI.

Sources: KGu2IiZuzUg (Momen), gD44gy3vIjY (dragonslayerbond).

---

## PART M — PER-VIDEO TAKEAWAYS (all 46 analyzed transcripts)

| Video | Creator | Key takeaways for the bot |
|---|---|---|
| [Everything You Need To Know About Grand Masters](https://youtu.be/Tb8mEJN3Sb0) | MrDrPancakes | Grand Masters overview: caps 1500/1400/1500/1300/1300; rank expectations UF/UE/UD; 2-1-2-1 decks; fragment rules (slots #1 and #5); goddess effects; level evenly; Red races |
| [Everything YOU Need To Get Ready For Grand Masters](https://youtu.be/Fiw_JGDWuwY) | MaybeVoid | Most complete GM guide: JP and TW (3-4-4-1) routes, holding rules, Red reward table, decks before/after scenario card, SR alternatives, 34% race-bonus target, 5 mistakes |
| [UF9 No Ancestors — GM Educational Run](https://youtu.be/BoFfm9dFdVc) | Victoria Frontier | UF9 without scenario card; align growth, sparks and deck; distance risk of year-end races; Red at late Dec; 12 Wisdoms possible without the card |
| [English Grand Masters Guide ft. Buena Vista](https://youtu.be/sM2ib4lNevE) | Fungal | Full JP run; 2 Speed/1 Wit/1 Stamina/group card/flex; holding an SP board (+28 SP/click); Stamina easy; ~3,300–3,500 SP target; Wisdom of the Sun best |
| [The Guide to Grandmasters Scenario](https://youtu.be/I2uhJMhN5wM) | Karma | GM mechanics walkthrough; 1500 GM Speed ≈ 1350 effective vs 1600 GC ≈ 1400 (small difference); more SP and hints; facility level-ups from year-end race wins |
| [GM Scenario Explained — Full Career](https://youtu.be/CHU3cKWkvSE) | KotaUnlocks | Level each goddess to 1 early (+5% each); don't hold early; all goddesses ≥ 3 by end; UF3 typical; ~200 SP extra from Red at the final |
| [Get UG without SSRs (GM)](https://youtu.be/WdGHhmfcnAc) | Miss Nekopon | JP-era GM basics; no scenario links; when holding is OK (Yellow for summer, Red for year-end); Blue triggers more group-card events → Passion Zone |
| [Grand Masters Quick Guide & Example Run](https://youtu.be/l5cM6YGe9_U) | Luminliztra | Prioritize Yellow/Red; Red for summer if many cards rainbow; Ramonu best card; pull advice for the scenario card |
| [COMPLETE GUIDE Grand Masters (Spanish)](https://youtu.be/yfhDW4l2oPs) | Malizh VT | Early-Dec 2026 Global estimate; goddess passive tables; Grand-Masters-era PvP calendar |
| [You'll Regret Playing GM Without THIS](https://youtu.be/4V2-Mc_poIk) | UmaTactics Pro. | Ancestors card is OP (extra chosen fragment, all-rainbow Passion Zone); activate Wisdoms ASAP |
| [A NEW ERA BEGINS — GM & CM23 Prep](https://youtu.be/1XlLEQWMkMI) | UmaTactics Pro. | CM23 Nakayama 2000 analysis; Front/Pace favored; Christmas Oguri and NY Kitasan top |
| [GM SR-deck UF method (JP)](https://youtu.be/QQk2Hi5Pc6c) | ぺが | Speed/Power/Wit or Guts SR decks reach UF; fragment-type steering; pop Wisdom 2 turns before objective races; Red every late Dec; Blue before debut |
| [Three-goddess support card (JP)](https://youtu.be/y1UWao_MWFY) | ぺが | Scenario group card makes strong stats routine; Guts builds; Passion Zone management |
| [Best Support Cards in Grand Masters](https://youtu.be/RUy6ab4lX5k) | The Rookie Trainer | Card-by-card GM evaluation; race bonus + Red; 5 mood effect ≈ 1% TE; El Condor Pasa 25% TE |
| [Which Support Cards Are Worth It Until L'Arc](https://youtu.be/z8VOcLyvbvw) | MooMooCows | Niche gold-skill cards to keep; debuffers in the highest-Wit-cap scenario; SP bonus trend |
| [Fine Motion UE (GM) VOD](https://youtu.be/45PTL737JpA) | FraudMotion | UE-level GM run (mostly gameplay, little commentary) |
| [CM23 Pisces Cup Parent Guide](https://youtu.be/997JbV-DdfQ) | JackieX | Pisces parents: Power+Stamina sparks; inherited uniques; NY Kitasan unique valid |
| [CM22 Aquarius Cup Guide](https://youtu.be/jOC4YBxj2DY) | JackieX | Dirt mile course analysis; Stamina 600–700; Power 1000–1100+; acceleration priority |
| [Late Surgers Pull Plan for GM](https://youtu.be/chCqoD81-Cs) | JackieX | Ramonu details; ~400 pulls ≈ 58% MLB; 120 free pulls; Daiichi Ruby debuff/ace evo |
| [End Closers Pull Plan for GM](https://youtu.be/Mhx6DSQT8-g) | JackieX | End-closer cards/trainees for the GM era; current-speed skills keep value in the late race |
| [Grand Concert Career Guide](https://youtu.be/tkPmZLgA6sc) | JackieX | Token formula; deck ratios by Speed growth; 3 songs per concert; aptitude goals |
| [The Minmaxxer's Guide to Grand Concert](https://youtu.be/Jl87u31Loz8) | Victoria Frontier | 2 coins ≈ 1 stat; early lessons cheaper; energy lessons from Year 2; friendship songs up to 55%; ≤ 2 outings left by Year 3 |
| [How To Push Grand Concert To Its Limits](https://youtu.be/P0gRK14KemI) | TopCutTactics | Speed growth → number of Speed cards; hint icon adds bond; mood first; plan tokens for the next song |
| [7 Tips — Grand Concert](https://youtu.be/Rgrwkf8fjSQ) | DorDyl | Racing is the worst button; hold energy lessons; save Guts tokens; friendship songs; lesson-count tricks |
| [How To Get Your First UF](https://youtu.be/JxslvCLERug) | MrDrPancakes | Speed/Wit/Power pacing checkpoints; Speed growth trainee; balance tokens |
| [10 reasons you don't get SS](https://youtu.be/DeHtITvj_ZQ) | MrDrPancakes | Use items; Wit early; check trainings before buying; bonds; flexibility |
| [Most Common Mistakes Analyzed](https://youtu.be/wKzW3gIb8Qo) | MrDrPancakes | When to restart; friendship-song targets 10%/35%; pacing |
| [Resting is RUINING Your Runs](https://youtu.be/vMzn2j1E56Y) | Static Nexus | Energy management via Wit/races/outings instead of rest; rest RNG 30/50/70 |
| [How to Build PERFECT Uma Stats](https://youtu.be/Za0mQ1bT2I8) | Static Nexus | Stat spreads per distance/style; Wit floors 300/400 |
| [How to Build PERFECT Legacy Parents](https://youtu.be/jPA4KWXLbt8) | Static Nexus | Affinity thresholds; 4-trainee loops; spark star odds; 9★ = +63 per lineage |
| [The NEW Ultimate Parenting Guide](https://youtu.be/yav8icoe5EA) | rae | Pink/white spark odds; 600/1100 thresholds; SS rank improves spark quality; affinity crucial for Grand Concert |
| [Minmaxxed Guide to Trackblazer](https://youtu.be/o-pNZkQu5X0) | Victoria Frontier | Race value ≈ 40–60 stats; item rules; two 60% megaphones for summer; clocks for Classic epithets |
| [Trackblazer Career Guide](https://youtu.be/OOlylL_ywLs) | JackieX | 50–65% race bonus; 34–37 races; Mile aptitude ≥ B; G1 rotations |
| [SS to UG (Advanced Trackblazer)](https://youtu.be/ZQNmEeQuMnQ) | mintyfreshbreath442 | Skip non-G1 races when training ≥ 80 incl. items; 5 G1s in a row at year end is worth the penalty |
| [7 Tips — Trackblazer](https://youtu.be/JgK6WGpZ_o4) | DorDyl | 30–40 races; training > 43 stats beats a G2/G3; avoid 4 in a row; save gold hammer for the Climax |
| [UF3 in new Unity Cup (Wit-maxx)](https://youtu.be/Cvys6YnN-rM) | dragonslayerbond | 6-Wit decks; Wit 400–500 Y1, 1200 Y2; never rest |
| [Complete Evaluation of Stamina Skills](https://youtu.be/HblegRha7Ys) | Victoria Frontier | Gold ≈ 200 Stamina, white ≈ 60; recovery must fire before the late race; course-specific timing |
| [What Skills Are Worth Buying](https://youtu.be/3nLckW9uP_U) | TopCutTactics | Greens +40/+60; golds 3.66× whites; avoid Lucky Seven and FOV skills |
| [How Much Acceleration Is Too Much](https://youtu.be/7qNujQ7DMZY) | LateSpurt | Acceleration value math; second acceleration ≈ 63% of the first |
| [Everything About Evo Skills](https://youtu.be/ANnEeqv1f-Q) | MrDrPancakes | Evo conditions are easy; usually take the evo; examples |
| [How To Always Hit Class 6](https://youtu.be/Vk17a6WAvq4) | TopCutTactics | Team Trials multiplier and point sources; Concentration; don't send Wit-max UEs |
| [How To DOMINATE 1st League of Heroes](https://youtu.be/L9pLEF88QWA) | UmaTactics Pro. | Tokyo 2400 analysis; team style alignment; gate 1/12 PDM break |
| [Properly Use Independent Training](https://youtu.be/KGu2IiZuzUg) | Momen | Auto mode beats most humans for parents; Stamina focus; scenario choice |
| [Independent Career — Optimise Auto-Training](https://youtu.be/gD44gy3vIjY) | dragonslayerbond | Data-driven auto settings; spark thresholds; card picks for auto |
| [How Long Do Your Cards Stay META](https://youtu.be/cKIVruWUvTM) | TopCutTactics | Card lifespans; Super Creek longest; SP-bonus value |
| [Why Ramonu Wit Is a MUST Pull](https://youtu.be/DAfmUwlpZN4) | TopCutTactics | Ramonu analysis; free pulls first; pull math |

---

## PART N — IMPLEMENTATION CHECKLIST (merge into UmaBot)

1. Add a **Grand Masters module**: board model (8 slots, left-dominant merge, #1/#5 color rule), goddess levels, Wisdom activation policy (B.8), Red timing for WBC/SWBC/final, a fragment-overflow guard before objective races, and a goal-skill choice at the end.
2. Add **deck templates** for Grand Masters before and after the scenario card, parameterized by Speed growth (0/10/20%).
3. **Grand Concert:** encode the friendship-song targets (10% by end of Junior, 35% in Senior), the restart rules, token-scarcity weighting (Guts tokens), energy-lesson usage and the lesson-count tricks.
4. **Trackblazer:** encode the race-value model (G1 ≈ 60, G2/G3 ≈ 50 stat-equivalent + epithet), skip thresholds (non-G1 if training ≥ 43, or ≥ 80 with items), the 3-race-streak rule with the year-end exception, and the item purchase table.
5. **Unity:** add a "Wit-maxx" rating mode.
6. **Parenting mode:** push target stats past 600/1100, keep unwanted A-aptitudes out, maximize G1 overlap for affinity, benchmark against Independent Training (Stamina focus).
7. **Final skill purchase:** knapsack + evo-skill constraints + course-specific recovery/acceleration timing (Part H).
8. **Team Trials submission:** choose runners for placement and gold procs, not rating.

---
## Part V — FULL VIDEO CATALOG (every guide found, grouped by topic)

Sorted by views within each group. ★ = transcript was pulled and analyzed for this file (its takeaways are already merged into Parts A–M; a few analyzed videos found by direct lookup appear only in Part M). Age is relative to 2026-11-17.

### Grand Masters (next/current scenario) (37 videos)

| | Title | Channel | Views | Age | Length | Link |
|---|---|---|---|---|---|---|
| ★ | [Uma Musume] Guaranteed growth training method in Grand Masters! Easily achieve UF rank even with... | ぺが【pega channel】 | 403K | 3y ago | 24:01 | https://youtu.be/QQk2Hi5Pc6c |
| ★ | 【ウマ娘】"三女神サポカ"で強ステータス量産可能⁉育成の立ち回りとコツ,編成例について詳しく解説‼グラマス環境は完全に破壊されました.../根性育成/長距離中距離育成可【祖にして導く者】 | ぺが【pega channel】 | 296K | 3y ago | 14:48 | https://youtu.be/y1UWao_MWFY |
|  | 【ウマ娘3】グラマス育成法『知識・初動・終盤』解説！強いウマ娘を作るためには！初動終盤育成理論【ウマ娘2周年 ラモーヌ ルビー ウマ娘プリティーダービー】 | NottinTV | 151K | 3y ago |  | https://youtu.be/HwPTd4QtQ9I |
|  | 【ウマ娘】『グラマス解体新書』 新シナリオ"グランドマスターズ"攻略 | ぽにちゃいちゃんねる | 74K | 3y ago | 24:57 | https://youtu.be/5lFHOxl2CtY |
| ★ | [Umamusume] Which Support Cards Are Worth It Until L’Arc? / Grandmasters Support Card Tier List | MooMooCows MooTuber ch. | 65,875 | 3w ago | 33:06 | https://youtu.be/z8VOcLyvbvw |
| ★ | Everything You Need To Know About Grand Masters | MrDrPancakes | 51,997 | 8d ago | 17:09 | https://youtu.be/Tb8mEJN3Sb0 |
| ★ | Finally an English Grand Masters Scenario Guide ft. Buena Vista | Fungal | 39,885 | 2mo ago | 28:34 | https://youtu.be/sM2ib4lNevE |
|  | Pulling On Ancestors Is Probably Worth It | MrDrPancakes | 26,244 | 1mo ago | 10:51 | https://youtu.be/w7mVXIfJdP8 |
|  | I'm Finally Having Fun Again! Grand Masters FULL Run. | IgorAkou | 24,015 | 3w ago | 43:01 | https://youtu.be/WfE81Hb1M9U |
| ★ | Get UG without SSRs!👑English Training Guide for Grand Masters Scenario! 🐎💙❤💛 | Miss Nekopon | 22,808 | 3y ago | 22:34 | https://youtu.be/WdGHhmfcnAc |
| ★ | [Grand Masters] Fine Motion UE Rank - Full Career VOD | FraudMotion | 22,610 | 13d ago | 26:48 | https://youtu.be/45PTL737JpA |
| ★ | Late Surgers Pull Plan Guide for Grand Masters / Umamusume: Pretty Derby | JackieX | 21,183 | 2w ago | 22:28 | https://youtu.be/chCqoD81-Cs |
| ★ | UF9 No Ancestors / Grandmaster Educational Run | Victoria Frontier - Uma Musume | 20,961 | 1d ago | 51:58 | https://youtu.be/BoFfm9dFdVc |
| ★ | The Best Support Cards in Grand Masters / Umamusume | The Rookie Trainer | 19,871 | 13d ago | 52:46 | https://youtu.be/RUy6ab4lX5k |
|  | I Hate Grand Concert So I Tried Grandmasters... (Umamusume) | IgorAkou | 19,578 | 2mo ago | 49:53 | https://youtu.be/-bPxKPCyyJ4 |
|  | 初心者でも簡単『UFランク』育成方法!!グランドマスターズ完全解説!!SR配布メインで可能!!立ち回り&新シナリオ仕組み徹底解説【ウマ娘 女神の叡智 ターボ シービー ラモーヌ サポカ 根性育成】 | ポムトム | 19K | 3y ago | 11:56 | https://youtu.be/0ZJKmdtFrao |
|  | You Should Probably Skip Ancestors If You Are F2P, Here Is Why. | Momen | 18,459 | 3mo ago | 29:21 | https://youtu.be/JzxQdigDmhE |
| ★ | The Guide to Grandmasters Scenario // Umamusume | Karma | 16,821 | 3w ago | 29:40 | https://youtu.be/I2uhJMhN5wM |
| ★ | You'll Regret Playing Grand Masters Without THIS. / Umamusume global | UmaTactics Pro. | 16,817 | 1mo ago | 8:06 | https://youtu.be/4V2-Mc_poIk |
|  | Uma Musume: Pretty Derby Grand Masters Guide | TGimlet | 14,127 | 2y ago | 3:17 | https://youtu.be/QV3Jn_Z9y1o |
| ★ | Everything YOU Need To Get Ready For Grand Masters | MaybeVoid | 13,417 | 2d ago | 19:09 | https://youtu.be/Fiw_JGDWuwY |
| ★ | End Closers Pull Plan Guide for Grand Masters / Umamusume: Pretty Derby | JackieX | 13,340 | 13d ago | 16:40 | https://youtu.be/Mhx6DSQT8-g |
|  | Grand Masters Umas (Characters) / Blind First Look | LightBirb | 13,133 | 19h ago | 55:37 | https://youtu.be/5so9e9YYUm4 |
|  | 【#ウマ娘】知って強くなろう　グランドマスターズ解説　基礎知識編 | ルル | 13K | 3y ago |  | https://youtu.be/qCMJP6ZZK30 |
| ★ | COMPLETE GUIDE Grand Masters / Umamusume: Pretty Derby | Malizh VT | 11,548 | 7d ago | 16:32 | https://youtu.be/yfhDW4l2oPs |
|  | Can F2P Players Reach UG Rank in Grand Masters? / Full Run / Uma Musume | Uma Global Enjoyer | 11,536 | 2mo ago | 28:54 | https://youtu.be/2u6SIInNtPk |
|  | 【ウマ娘】グラマス「結晶育成」　根性育成に結晶の効果を重視した育成法を紹介！ | ふくふくのウマ娘攻略育成チャンネル | 9.9K | 3y ago |  | https://youtu.be/b-WG2vK8URg |
| ★ | Umamusume Grand Masters Scenario Explained - Full Career Walkthrough | KotaUnlocks | 6,993 | 9d ago | 44:51 | https://youtu.be/CHU3cKWkvSE |
| ★ | CM23: PISCES CUP PARENT GUIDE / 1st Grand Masters Champions Meeting / Umamusume: Pretty Derby | JackieX | 6,894 | 6h ago | 22:15 | https://youtu.be/997JbV-DdfQ |
| ★ | Grand Masters Quick Guide & Example Run / Umamusume Pretty Derby | Luminliztra | 6,699 | 1mo ago | 24:54 | https://youtu.be/l5cM6YGe9_U |
|  | TRAINING IN THE GRAND MASTERS / Uma Musume: Pretty Derby | Gufaq | 5,432 | 1y ago | 26:11 | https://youtu.be/6KLxqYmik14 |
|  | CAN I REACH UE RANK ON GRAND MASTERS?? | IgorAkou | 4,326 | Streamed 2d ago | 5:03:30 | https://youtu.be/rmVOdyKE5FA |
|  | How to play Grand Masters? | MaybeVoid | 3,894 | Streamed 3w ago | 3:04:49 | https://youtu.be/Sabo448TGzg |
|  | CAN I REACH UE RANK ON GRAND MASTERS TODAY??? (please say yes) | IgorAkou | 3,171 | Streamed 15h ago | 4:55:40 | https://youtu.be/wI40SfVQoY0 |
|  | [Umamusume] The complete guide to 3 goddesses (Grandmaster scenario guide) | CappuChino's gacha hut | 2,727 | 3y ago | 17:54 | https://youtu.be/LcDkIeBKJWU |
|  | [Grand Masters] El Condor Pasa UE1 Rank - Full Career VOD | FraudMotion | 2,385 | 1mo ago | 25:03 | https://youtu.be/Wt1AAEFKJLI |
|  | 【ウマ娘】 グランドマスターズ育成 効果的な女神Lv上げ | ふろぉれんすchannel | 360 | 3y ago | 4K | https://youtu.be/sQdtxhYMYqY |

### Grand Concert / Grand Live (33 videos)

| | Title | Channel | Views | Age | Length | Link |
|---|---|---|---|---|---|---|
| ★ | Grand Concert Career Guide - How to Optimize and get Higher Ratings / Umamusume: Pretty Derby | JackieX | 147,521 | 3mo ago | 34:46 | https://youtu.be/tkPmZLgA6sc |
| ★ | The Minmaxxer's Guide to Grand Concert | Victoria Frontier - Uma Musume | 107,332 | 3mo ago | 22:51 | https://youtu.be/Jl87u31Loz8 |
|  | GRAND CONCERT/LIVE GUIDE【Uma musume/edit21.8h/picture10.4h】 | セリル[seriru] | 87,276 | 4mo ago | 9:22 | https://youtu.be/qtBIDV5wUms |
|  | Simple Fixes To Get Better Grand Live Runs | MrDrPancakes | 63,315 | 3mo ago | 14:32 | https://youtu.be/oKgEfnwMXIc |
|  | BEST Grand Live Guide! (EVERYTHING Explained) / Umamusume: Pretty Derby | Static Nexus | 61,291 | 3mo ago | 27:02 | https://youtu.be/mIB8xBRyK1Q |
|  | Super Useful Tips & Tricks for Grand Concert Scenario! Uma Musume 1.5 | Henry Handsome Derby | 56,219 | 3mo ago | 9:13 | https://youtu.be/YXqOZC0Noqo |
| ★ | How To Push Grand Concert To Its Limits! How To Rank Up Your Umas In Umamusume | TopCutTactics | 56,099 | 1mo ago | 25:36 | https://youtu.be/P0gRK14KemI |
|  | I Figured Out Stamina in Grand Live | MrDrPancakes | 55,505 | 3mo ago | 13:16 | https://youtu.be/7WdzeMraSNE |
|  | [Eng] How to Play GRAND LIVE! New Training Scenario in Uma Musume Pretty Derby Game | Miss Nekopon | 52,112 | 4y ago | 11:54 | https://youtu.be/LN2SSRmtthM |
|  | Which Speed & Wit SRs Are Actually The Best in Grand Live? | MrDrPancakes | 51,333 | 3mo ago | 16:53 | https://youtu.be/vX9UxVKYS7Y |
|  | How To Make Good Umas in Grand Live | MrDrPancakes | 42,286 | 3mo ago | 33:57 | https://youtu.be/LWcPt4Oxblw |
|  | UMAMUSUME GRAND LIVE.EXE | ThomCout | 42,071 | 3mo ago | 7:03 | https://youtu.be/GtGvkrn3HIc |
|  | Grand Concert/ Grand Live: Comprehensive Overview & Strategy Guide | LightBirb | 40,732 | 3mo ago | 47:57 | https://youtu.be/Tu97NGjHLxo |
|  | Watch This Before Grand Live Comes Out | MrDrPancakes | 36,145 | 3mo ago | 43:21 | https://youtu.be/PvwMQCNlfU8 |
| ★ | 7 Essential Tips To Get Higher Rating In Grand Concert (Live) Scenario | DorDyl | 36,036 | 3mo ago | 12:46 | https://youtu.be/Rgrwkf8fjSQ |
|  | How To Make Parents For GRANDLIVE (Umamusume Parent Looping Guide) | mintyfreshbreath442 | 31,051 | 4mo ago | 18:49 | https://youtu.be/_xgf8FXmvHw |
|  | How to Achieve And Stay In Class 6 / Updated Team Trials Guide (Grand Concert Era) | DorDyl | 29,573 | 3mo ago | 19:54 | https://youtu.be/d-rkiEn2R1M |
|  | Team Trials Guide - Grand Concert [BEST UMAS, STATS, SUPPORT CARDS] / Umamusume: Pretty Derby | JackieX | 27,275 | 2mo ago | 29:42 | https://youtu.be/ZE2vc1Mu0Dw |
|  | [Umamusume] Our Grand Concert Scenario Guide | MooMooCows MooTuber ch. | 24,210 | 3mo ago | 17:40 | https://youtu.be/6Yxi1qInUic |
|  | How To Build BROKEN Decks In GRANDLIVE (Umamusume Grandlive Deckbuilding Guide) | mintyfreshbreath442 | 24,092 | 4mo ago | 16:01 | https://youtu.be/bQOCJkcO9-0 |
|  | CM17 Virgo Cup Strategy Guide / How to WIN a Dirt Medium in the Grand Concert Era! | rae | 21K | 3mo ago |  | https://youtu.be/QSde_dnzVhI |
|  | 🎵 The ULTIMATE GUIDE for GRAND CONCERT🎵 / Umamusume: Pretty Derby 🐴 | Danko | 19,216 | 3mo ago | 17:49 | https://youtu.be/FwLTRFU_hKc |
|  | EVERY Support Cards for Grand Concert Deck Building / Umamusume: Pretty Derby | JackieX | 19,199 | 3mo ago | 19:14 | https://youtu.be/z3r39u1hVMo |
|  | UF9 Rank - Grand Live Full Run (JP) / Uma Musume | Uma JP Enjoyer | 18,587 | 8mo ago | 29:30 | https://youtu.be/GxuXfug4DBU |
|  | You WILL Regret Playing Grand Concert Without THIS. (Day 1 Guide) / Umamusume global | UmaTactics Pro. | 17,459 | 3mo ago | 8:24 | https://youtu.be/u2c2QTIhZEM |
|  | A Comprehensive Guide To Grand Live/Concert in Umamusume | Momen | 16,919 | 3mo ago | 17:29 | https://youtu.be/yPkiWMJra3U |
|  | This is OUR GRAND CONCERT | MaybeVoid | 15,018 | 3mo ago | 40:41 | https://youtu.be/MIBtHRnqy70 |
|  | Uma Musume: Pretty Derby Grand Live Guide | TGimlet | 12,471 | 2y ago | 2:41 | https://youtu.be/ozmBEgeDI2w |
|  | Umamusume Grand Live (ULTIMATE GUIDE) / Everything You Need To Know / NO Yapping, To The Point! | Torena Chan | 11,404 | 3mo ago | 2:11 | https://youtu.be/c4K2TznISm8 |
|  | It's time for the GRAND CONCERT!! | rintaichou | 4,377 | Streamed 3mo ago | 6:19:50 | https://youtu.be/jPPWvbdGuFQ |
|  | A Complete Guide for Our Grand Concert/Live (Umamusume) | IgorAkou | 1,540 | 3mo ago | 6:18 | https://youtu.be/JKEM-LZMuCw |
|  | El Condor Pasa Training Gameplay — Reached UF! 【Grand Concert Scenario】【Umamusume: Pretty Derby】 | UmaStorm | 1,251 | 1mo ago | 33:48 | https://youtu.be/Fp56jb7oy3I |
|  | Uma Musume Grand Live UF Rank Taiki Shuttle | ToumaZ-san | 832 | 3mo ago | 29:30 | https://youtu.be/Zazukhr1iM8 |

### Trackblazer / MANT (28 videos)

| | Title | Channel | Views | Age | Length | Link |
|---|---|---|---|---|---|---|
|  | Simple Trackblazer mistakes you are probably making | MrDrPancakes | 177,614 | 8mo ago | 9:04 | https://youtu.be/LFjrhD42Oas |
|  | This Is How You MAKE A NEW TRACK / Trackblazer Ace Run Example | Victoria Frontier - Uma Musume | 167,182 | 9mo ago | 49:04 | https://youtu.be/Z4czYN3Sgrs |
|  | Track blazer Guide【Uma musume/edit24h/picture correction1.3h】 | セリル[seriru] | 151,169 | 8mo ago | 13:24 | https://youtu.be/_iK-rB8gwq4 |
|  | [Umamusume] MANT Guide / Learning MANT 101 / | MooMooCows MooTuber ch. | 143,904 | 9mo ago | 34:11 | https://youtu.be/05dI1xkIEIM |
| ★ | Trackblazer Career Guide - How to Optimize and get Higher Ratings / Umamusume: Pretty Derby | JackieX | 132,747 | 8mo ago | 23:45 | https://youtu.be/OOlylL_ywLs |
| ★ | 7 Essential Tips To Get Higher Rating In Trackblazer Scenario | DorDyl | 117,780 | 8mo ago | 16:23 | https://youtu.be/JgK6WGpZ_o4 |
| ★ | The Minmaxxed Guide to Trackblazer: Start Of The Climax | Victoria Frontier - Uma Musume | 104,675 | 8mo ago | 16:32 | https://youtu.be/o-pNZkQu5X0 |
|  | This is How To GUTS DECK In Trackblazer / UG1 Rating Run Example | Victoria Frontier - Uma Musume | 92,874 | 9mo ago | 30:01 | https://youtu.be/aLvZ4oVXOUA |
|  | BEST Trackblazer Guide! (EVERYTHING Explained) / Umamusume: Pretty Derby | Static Nexus | 79,145 | 7mo ago | 34:38 | https://youtu.be/f49Dpki6_9A |
|  | Everything You Need To Know To WIN Trackblazer // Uma Musume | Rednu | 67,415 | 8mo ago | 40:56 | https://youtu.be/_qtksY6N8Oo |
|  | Support Cards for Trackblazer Deck Building / Umamusume: Pretty Derby | JackieX | 49,261 | 8mo ago | 14:38 | https://youtu.be/BD1v8OzIhwI |
|  | Tips From The Best Trackblazer Player (It actually works!) | MrDrPancakes | 49,064 | 4mo ago | 18:00 | https://youtu.be/CZp-pYhi4HY |
|  | A Complete Guide For Trackblazer/Make A New Track (Umamusume) | IgorAkou | 45,294 | 8mo ago | 7:37 | https://youtu.be/prKZF7sYS9o |
|  | Uma Musume: Pretty Derby Make a New Track (Trackblazer) Training Guide | TGimlet | 44,047 | 2y ago | 3:56 | https://youtu.be/02gQgl0j--I |
|  | How to make a Trackblazer Deck (F2P+) // Uma Musume Guide | Rednu | 35,898 | 7mo ago | 46:38 | https://youtu.be/a-d1FCo_yEc |
|  | My BIGGEST Tips for Optimizing Trackblazer runs in Umamusume! | rae | 24,139 | 6mo ago | 29:30 | https://youtu.be/X5kDJMcmqu4 |
| ★ | How to Go From SS to UG (ADVANCED TRACKBLAZER TIPS) Umamusume Guide | mintyfreshbreath442 | 23,652 | 7mo ago | 47:45 | https://youtu.be/ZQNmEeQuMnQ |
|  | Team Trials Guide - Trackblazer (Stats, Decks, Examples) / Umamusume: Pretty Derby | JackieX | 18,914 | 7mo ago | 22:09 | https://youtu.be/XspK25ec-nY |
|  | Your Early MANT Guide Is Here & Why Race Bonus Matters More Than You Think / Umamusume Pretty Derby | Momen | 14,567 | 10mo ago | 13:04 | https://youtu.be/WLzHo1VleT4 |
|  | SS Rating! Easy One and Done Pisces Cup Ace MANT Guide in Uma Musume Pretty Derby | JockiSan | 13,738 | 8mo ago | 4:35 | https://youtu.be/dkIxYjqwGFM |
|  | TRACKBLAZER FULLY EXPLAINED! WHAT TO BUY! WHAT RACES TO DO! And more! - Uma Musume | Shanaha | 12,498 | 7mo ago | 19:12 | https://youtu.be/Q5HTdl47zIk |
|  | MANT Prep Guide What You NEED to Do Now! | MrDrPancakes | 12,323 | 9mo ago | 5:09 | https://youtu.be/Cbghl1-Lrcw |
|  | ADVANCED Deck Building Guide - How To LEVEL UP Your Careers (Umamusume Trackblazer Guide) | mintyfreshbreath442 | 11,278 | 7mo ago | 52:54 | https://youtu.be/DTonaF1_fys |
|  | Umamusume Make a New Track (ULTIMATE GUIDE) / Everything You Need To Know / NO Yapping, To The Point | Torena Chan | 6,844 | 8mo ago | 2:13 | https://youtu.be/GxbsWkpm6yc |
|  | The ULTIMATE Dirt Uma?! El Condor Pasa EASY S Rank Guide! (Trackblazer Umamusume) | Willy Patt | 2.2K | 7mo ago | 12:34 | https://youtu.be/zBS2VBhufQM |
|  | The SECRET to Team Trials in Trackblazer | markillus | 2,030 | 5mo ago | 1:02:05 | https://youtu.be/2Z7mqKK_S3o |
|  | Don’t Choose the Wrong Acceleration Skills! Champions Meeting Guide / TrackBlazers - Uma Musume | Drea | 1.5K | 7mo ago |  | https://youtu.be/1ZGRiEm7GHY |
|  | TrackBlazer / MaNT Guide in 2 Minutes - Uma Musume Pretty Derby | Drea | 619 | 8mo ago | 2:29 | https://youtu.be/6t9tuAiVSG0 |

### Unity Cup / Aoharu (19 videos)

| | Title | Channel | Views | Age | Length | Link |
|---|---|---|---|---|---|---|
|  | UNITY CUP FULLY EXPLAINED! HOW TO USE SPIRIT BURSTS! WHY WIT IS IMPORTANT! FULL GUIDE! - Uma Musume | Shanaha | 178,187 | 1y ago | 11:18 | https://youtu.be/IylhUClElZk |
|  | How to Get Higher Rating in Unity Cup / 5 Essential Tips [Umamusume] | DorDyl | 136,883 | 1y ago | 7:11 | https://youtu.be/_WUNqUsC_UM |
|  | BEST Unity Cup Guide (EVERYTHING Explained) / Umamusume: Pretty Derby | Static Nexus | 124,545 | 1y ago | 16:35 | https://youtu.be/XNhVyWNOdcE |
|  | Unity Guide【uma musume/draw 3h/edit13.1h】 | セリル[seriru] | 101,658 | 1y ago | 8:51 | https://youtu.be/qA-0LEjb42A |
|  | Unity Cup Career Guide - How to Optimize and get Higher Ratings / Umamusume: Pretty Derby | JackieX | 74,161 | 1y ago | 18:24 | https://youtu.be/w7Uc-4ClhvY |
|  | Unity Cup Explained: The REAL Way to Train / Umamusume Unity Cup Full Playthrough | Rednu | 72,306 | 1y ago | 1:21:06 | https://youtu.be/TSFu6RpI4ls |
|  | UMAMUSUME UNITY CUP.EXE | ThomCout | 66,313 | 3mo ago | 8:59 | https://youtu.be/weVQ2Oua8qk |
|  | [Umamusume] Unity Cup Guide | MooMooCows MooTuber ch. | 63,980 | 1y ago | 23:02 | https://youtu.be/i1hLXeO1BWY |
|  | Unity Cup Umamusume (ULTIMATE AOHARU GUIDE) / How To Win, New Mechanics, Training, Tips, AND MORE! | Torena Chan | 52,449 | 1y ago | 3:59 | https://youtu.be/GN9Tv2P3lAc |
|  | The Witmaxxing Strategy [Umamusume] | DorDyl | 43,588 | 1y ago | 9:39 | https://youtu.be/gOa75jae7eo |
|  | the new Unity Cup is CRAZY | lickinglightbulbs | 42,903 | 4mo ago | 33:30 | https://youtu.be/oKm-5fBKVvU |
|  | WITMAXXING IS THE UNITY CUP META | lickinglightbulbs | 39,633 | 3mo ago | 18:43 | https://youtu.be/QkbifCPh61I |
|  | URA AND UNITY CUP UPDATED! EVERYTHING YOU NEED TO KNOW ABOUT THE EARLY BALANCE CHANGES! - UMA MUSUME | Shanaha | 38,322 | 4mo ago | 11:51 | https://youtu.be/PWrQhPF1E2g |
|  | Unity Cup Scenario Guide (FULL Breakdown + Flowchart) / Umamusume Masterclass | Dewloren | 20,948 | 11mo ago | 1:23:50 | https://youtu.be/WLhvCNLl1oQ |
|  | Everything You Need To Know About UNITY CUP (Umamusume) | IgorAkou | 18,443 | 1y ago | 4:50 | https://youtu.be/mBP28Vokexk |
| ★ | How I hit 𝕌𝔽𝟛 in the new Unity Cup / Wit-maxxing is 𝐁𝐫𝐨𝐤𝐞𝐧  / Umamusume guide | dragonslayerbond | 15,541 | 4mo ago | 31:28 | https://youtu.be/Cvys6YnN-rM |
|  | How to Get U Rank Even as a Beginner! / Umamusume Unity Cup Update | Willy Patt | 9,806 | 4mo ago | 5:41 | https://youtu.be/t5BdAy3ExJE |
|  | HOW TO GET YOUR FIRST UG/UF IN UMAMUSUME GLOBAL USING UNITY CUP / UMAMUSUME GUIDE AND FULL RUN | Fried Rice Gaming | 6,498 | 4mo ago | 14:07 | https://youtu.be/2AicSZV1XCQ |
|  | Make Better Parents - Unity Cup is Much Easier Than It Looks / Umamusume: Pretty Derby | Zelarinth | 6,438 | 11mo ago | 10:27 | https://youtu.be/N8tK0GOWgQ0 |

### URA Finale (14 videos)

| | Title | Channel | Views | Age | Length | Link |
|---|---|---|---|---|---|---|
|  | THIS IS THE POWER OF WIT! How to Beat the URA Finale ONLY TRAINING WIT - Uma Musume | Shanaha | 263,430 | 1y ago | 14:24 | https://youtu.be/bSqzxdJots4 |
|  | Uma Musume! URA Full Training guide! (KyouK Edition) | Kyou K | 206,653 | 1y ago | 10:42 | https://youtu.be/694kP1_e3SI |
|  | 【Old】Beginner's Skills Guide URA＆Aohal【Uma musume/edit 26.1h】 | セリル[seriru] | 171,487 | 1y ago | 12:49 | https://youtu.be/hvGyO_2wQzs |
|  | Easiest Way To Win URA Finale! NO SSR! Global EN Umamusume Pretty Derby | Miss Nekopon | 146,265 | 1y ago | 13:01 | https://youtu.be/CExSlhcbnzg |
|  | Complete URA Finale Guide & Training Flowchart / Career Masterclass Ep.2 / Umamusume: Pretty Derby | Dewloren | 137,785 | 1y ago | 1:19:27 | https://youtu.be/BbZHG-unRK0 |
|  | Step By Step F2P URA Career Guide. | PrimePokke | 54,994 | 1y ago | 53:08 | https://youtu.be/To5A5oR1ibk |
|  | What Changed in URA Finale? New Features & Mechanics Explained | Rednu | 10,204 | 4mo ago | 21:28 | https://youtu.be/SH8wmxz7ipU |
|  | Uma Musume how to win URA finale races easily, best builds and strategies for each character type | Kibbles Gaming | 6,834 | 1y ago | 16:18 | https://youtu.be/x4jDSYHTehg |
|  | [UNCUT][F2P] Uma Musume Guide to S+ rank in URA Finale Scenerio | CreamMoon | 1,033 | 8mo ago | 22:06 | https://youtu.be/T-39LXC3UYI |
|  | El Condor Pasa URA Finale Career Clear [F2P Guide] / Uma Musume Pretty Derby Global (English) | STEPX Gaming | 702 | 1y ago | 46:09 | https://youtu.be/kCpa0v3rF6g |
|  | Symboli Rudolf URA Finale Career Clear [F2P Guide] / Uma Musume Pretty Derby Global (English) | STEPX Gaming | 149 | 1y ago | 41:08 | https://youtu.be/Z1CvhGLnYa8 |
|  | Haru Urara URA Finale Career Clear [F2P Guide] / Uma Musume Pretty Derby Global (English) | STEPX Gaming | 141 | 1y ago | 46:33 | https://youtu.be/Ihc_jnblETo |
|  | Curren Chan URA Finale Career Clear [F2P Guide] / Uma Musume Pretty Derby Global (English) | STEPX Gaming | 109 | 1y ago | 30:03 | https://youtu.be/HGNwS0_wVpQ |
|  | Vodka URA Finale Career Clear [F2P Guide] / Uma Musume Pretty Derby Global (English) | STEPX Gaming | 109 | 1y ago | 36:37 | https://youtu.be/Rdsst_NCjy8 |

### Parents, sparks, inheritance, affinity (38 videos)

| | Title | Channel | Views | Age | Length | Link |
|---|---|---|---|---|---|---|
|  | HOW TO MAKE THE BEST LEGACY PARENTS BY FARMING SPARKS PROPERLY - Uma Musume | Shanaha | 351,259 | 1y ago | 12:37 | https://youtu.be/KoGzxvdd5g0 |
|  | Uma Musume Sparks Guide! How to make the PERFECT legacy Uma! | Kyou K | 315,410 | 1y ago | 8:29 | https://youtu.be/cARW1qGoc90 |
|  | EVERYTHING You Need To Know About Sparks — Umamusume Global | Rednu | 223,288 | 1y ago | 39:10 | https://youtu.be/ar4tHqcjXNk |
|  | Beginner's Sparks Guide【uma musume/edit26.3h】 | セリル[seriru] | 223,230 | 1y ago | 13:11 | https://youtu.be/CNrEIuwOde4 |
|  | ULTIMATE Spark Guide - EVERYTHING About SPARKS! / Umamusume: Pretty Derby | Static Nexus | 150,130 | 1y ago | 8:55 | https://youtu.be/3AC66urkXOw |
|  | Uma Musume Spark Farming (FASTEST WAY) / ULTIMATE GUIDE - Uma Musume Sparks, Uma Musume Sparks Guide | Torena Chan | 149,172 | 1y ago | 2:07 | https://youtu.be/SopqbxkO00A |
| ★ | How to Build PERFECT Legacy Parents! (Affinity, Sparks, Parent Looping) / Umamusume: Pretty Derby | Static Nexus | 138,247 | 4mo ago | 20:14 | https://youtu.be/jPA4KWXLbt8 |
|  | What Is Looping in Umamusume? Step-by-Step Guide for Beginners | Tuglow | 104,125 | 1y ago | 14:19 | https://youtu.be/SCOICPe50yc |
|  | Uma Musume! Legacy + Support Deck guide (KyouK edition) | Kyou K | 100,560 | 1y ago | 6:44 | https://youtu.be/qrREcYnZfjQ |
|  | Umamusume Parenting 101 / Parent Looping & Independent Training | LightBirb | 87,705 | 3mo ago | 52:43 | https://youtu.be/0fHxGjOu-T8 |
|  | How to Build Parents in Uma Musume: Pretty Derby | TGimlet | 86,973 | 9mo ago | 9:15 | https://youtu.be/pxpPdCtgJn0 |
| ★ | How To Properly Use Independent Training. (It Makes Better Parents Than You.) | Momen | 83,413 | 3mo ago | 18:23 | https://youtu.be/KGu2IiZuzUg |
|  | How You Can Make The Best Parents on Global / Umamusume | The Rookie Trainer | 71,612 | 1mo ago | 20:15 | https://youtu.be/jOG1dsXuJtc |
|  | [Uma Musume] How to train powerful parents in Uma Musume from a jp veteran | MooMooCows MooTuber ch. | 70,614 | 1y ago | 28:51 | https://youtu.be/02LynbDgNWw |
|  | How I make GOOD Legacies and Parents in Umamusume! | rae | 65,845 | 10mo ago | 26:20 | https://youtu.be/-lt_5LRhtuQ |
| ★ | The NEW, ULTIMATE Parenting Guide for Umamusume! | rae | 55,243 | 3mo ago | 27:13 | https://youtu.be/yav8icoe5EA |
|  | I Hired a Coach To Teach Me How to Make INSANE Parents... (Umamusume Guide Video) | mintyfreshbreath442 | 39,205 | 1mo ago | 35:32 | https://youtu.be/dXQGock8jnM |
|  | WHAT WE KNOW SO FAR - Auto Farming for Parents and Legacies in Umamusume! | rae | 36,596 | 3mo ago | 14:11 | https://youtu.be/LZBwHb51Nyc |
|  | How To Make Insane Parents! Trying To Explain The Mess Of Parent Farming In Uma | TopCutTactics | 31,323 | 1mo ago | 23:32 | https://youtu.be/iy4j7LVySrU |
|  | Beginner's Guide On Inheritance/Inspiration In Umamusume | IgorAkou | 28,881 | 1y ago | 5:53 | https://youtu.be/HQIi0TZ-Uyo |
|  | How To Make INSANE Parents - Parent Looping Guide (Umamusume Guide) | mintyfreshbreath442 | 28,300 | 7mo ago | 28:49 | https://youtu.be/tNIzgYcDxso |
|  | Uma Musume Parents (ULTIMATE GUIDE) How To Choose, Training, ALL BEST TIPS / Uma Musume Parent Guide | Torena Chan | 26,439 | 1y ago | 3:16 | https://youtu.be/locWcKTEI4k |
|  | I used Independent Training on parent farming for a week! / My Setup and Results | rae | 21,547 | 2mo ago | 13:58 | https://youtu.be/H6JGIM9j3QQ |
|  | How To Make Very Strong Parents In Umamusume Pretty Derby | Momen | 21,180 | 4mo ago | 18:58 | https://youtu.be/KX5DBEe9rqk |
|  | Parent Sparks Explained: Maximize Your Odds in Umamusume! | rae | 17,250 | 9mo ago | 15:38 | https://youtu.be/JocBX0Xp-ks |
|  | The ULTIMATE Key to Stop Making Homeless Parents / Umamusume | GucciRatKingOF | 14,146 | 2mo ago | 18:10 | https://youtu.be/VLOAts0ew3o |
|  | Build STRONGER Umas / Umamusume Legacy Quick Guide | Maiki Musume | 12,873 | 1y ago | 4:38 | https://youtu.be/omFBZXMTHOs |
|  | NEW RACE MECHANICS! UPDATED SKILLS! ADJUSTED AFFINITY AND MORE! - Uma Musume Balance Patch Rundown | Shanaha | 12,220 | 4mo ago | 17:24 | https://youtu.be/IVtleH840l8 |
|  | How to build END GAME 9 star spark legacies, late game spark guide, advanced tips, Uma Musume | Kibbles Gaming | 11,916 | 1y ago | 11:47 | https://youtu.be/_3qVTyyXmkc |
|  | LEGACY / INHERITANCE GUIDE / Uma Musume | Yajirushi | 9,230 | 1y ago | 11:45 | https://youtu.be/JQCDRVa_P_o |
|  | Uma Musume Inheritance Guide (FAST & EASY) / ULTIMATE GUIDE - Inheritance Uma Musume | Torena Chan | 9,027 | 1y ago | 2:05 | https://youtu.be/DQ08beYsXuk |
|  | The Complete Spark Guide in Umamusume – Blue, Green, White, Pink Explained | Tuglow | 8,297 | 1y ago | 22:56 | https://youtu.be/hXqZQIkz2nM |
|  | Sparks, Legacy, and Affinity: Uma Inheritance 101【Uma Musume】 | Maygi | 6,370 | 1y ago | 8:21 | https://youtu.be/uWXzcjBlqM0 |
|  | Umamusume Affinity Guide (NO YAPPING!) Everything You Need To Know! / Uma Musume Gold Ship | Torena Chan | 6,134 | 9mo ago | 2:45 | https://youtu.be/UwNta5w1ppM |
|  | [Umamusume] The inheritance Guide you need! (Revised) | CappuChino's gacha hut | 2,863 | 4y ago | 29:13 | https://youtu.be/Ar19_bE_4bo |
|  | Umamusume Sparks Farming Guide / Easy Tips for Beginners & Intermediate Players | Willy Patt | 2,333 | 1y ago | 20:20 | https://youtu.be/3r8EfLnDGSk |
|  | Umamusume Pretty Derby How Does Affinity Work & What Is Affinity In Umamusume Pretty Derby | AlphaZin | 2,003 | 1y ago | 2:35 | https://youtu.be/ab36YV1H4Sc |
|  | Umamusume - Sparks Explained and how to farm them | Salt Powered | 998 | 1y ago | 2:38 | https://youtu.be/m3V2KfMmDrI |

### Support cards, decks, tier lists, pulls (62 videos)

| | Title | Channel | Views | Age | Length | Link |
|---|---|---|---|---|---|---|
|  | FIX Your Support Card Deck! - BUILDS, TRICKS, TIPS / Umamusume: Pretty Derby | Static Nexus | 281,385 | 1y ago | 16:07 | https://youtu.be/AuRwCC--9mI |
|  | The ULTIMATE Max Uncap SR Card Tier List — Umamusume Global | Rednu | 186,591 | 1y ago | 48:08 | https://youtu.be/AJWQ-hAW1pU |
|  | Beyond Dreams Complete Guide / Basic Mechanics, US Rank Training Strategy, and Best Support Card | ろくほわやで | 159K | 8mo ago | 19:12 | https://youtu.be/Ucx_UZrH8tY |
|  | 4 years of support guide【uma musume/edit43h】 | セリル[seriru] | 145,930 | 1y ago | 8:20 | https://youtu.be/Ao_xvKLyytM |
|  | How To Get An SS Rank Uma Using A F2P Deck // Uma Musume | Rednu | 129,107 | 8mo ago | 2:26:43 | https://youtu.be/XJTQrma4dUI |
|  | [Umamusume] What to pull for the next 4 months / 2026 Q3 Banner Overview / Gacha Guide | MooMooCows MooTuber ch. | 114K | 3mo ago |  | https://youtu.be/G5C_bJUDnYY |
|  | 2nd Anniversary SSR Selector – What Should You Choose? / Umamusume: Pretty Derby | JackieX | 77,932 | 8d ago | 22:38 | https://youtu.be/J5EmvvSjkWA |
|  | Uma Musume SSR Support Card Tier List | TGimlet | 71,823 | 1y ago | 4:27:08 | https://youtu.be/sKB7ADqjByg |
| ★ | Why Is Ramonu Wit A MUST Pull? How To Effectively Pull For Mejiro Ramonu! An Umamusume Analysis | TopCutTactics | 66K | 1mo ago | 11:46 | https://youtu.be/DAfmUwlpZN4 |
|  | [Umamusume] Front Runners Are So Cooked, Takamatsunomiya Kinen Edition / CM21 Tier list & Guide | MooMooCows MooTuber ch. | 66K | 1mo ago | 12:31 | https://youtu.be/dy7o1TAhB_Q |
|  | Uma Musume BEST SR Cards (ULTIMATE GUIDE) / NO Yapping & To The Point / Uma Musume SR Support | Torena Chan | 60,450 | 1y ago | 3:20 | https://youtu.be/ZnQN5ZRkGpI |
| ★ | How Long Do Your Cards Stay META?! An Umamusume Card Analysis | TopCutTactics | 44,736 | 1mo ago | 11:50 | https://youtu.be/cKIVruWUvTM |
|  | Uma Musume BEST Support Cards (ULTIMATE GUIDE) / No Yapping / Uma Musume Support Card Guide | Torena Chan | 38,761 | 1y ago | 2:27 | https://youtu.be/rcw9e5MK78Q |
|  | Essential Support Card TIPS Every Umamusume Player Should Know! | Miss Nekopon | 31,504 | 1y ago | 5:29 | https://youtu.be/S6cVN6bp2fY |
|  | Beginner's Guide for Support Cards in Umamusume | IgorAkou | 31,362 | 1y ago | 5:26 | https://youtu.be/IKLPH9q8vnw |
|  | CM21: CAPRICORN CUP GUIDE [BEST UMAS, STATS, SKILLS, & SUPPORT CARDS] / Umamusume: Pretty Derby | JackieX | 31,217 | 1mo ago | 29:00 | https://youtu.be/cqHwdTF6t1o |
|  | Ranking Umamusume Unique Skill Animations! (Tier List) | peachy 𓆩♡𓆪 | 29,808 | 12d ago | 18:39 | https://youtu.be/yYcsAfeHJak |
|  | The Data Is In - Support Cards You Should Use For Independent Training / Umamusume: Pretty Derby | Zelarinth | 28,414 | 3mo ago | 11:02 | https://youtu.be/yGI-pruujIc |
|  | Why You Should Run Friend Support Card in Umamusume | DorDyl | 26,978 | 1y ago | 4:37 | https://youtu.be/lzQ9D6DRcnA |
|  | 1.5th Anniversary Support Card Ticket Recommendation Tier List | DorDyl | 26,488 | 4mo ago | 23:32 | https://youtu.be/hPaZtXfyOOE |
| ★ | CM22: AQUARIUS CUP GUIDE [BEST UMAS, STATS, SKILLS, & SUPPORT CARDS] / Umamusume: Pretty Derby | JackieX | 23,325 | 11d ago | 33:41 | https://youtu.be/jOC4YBxj2DY |
|  | Your Deck Is Capping You (My First Coaching Session) / Umamusume | Tuglow | 19,557 | 9mo ago | 16:49 | https://youtu.be/ob3jzZHbkjQ |
|  | Everything You Need to Know About Support Cards / Uma Musume: Pretty Derby | TGimlet | 17,415 | 1y ago | 5:09 | https://youtu.be/9x6LlkNjdso |
|  | Reviewing ALL Cards After Tachyon and Before Ramonu... YES ALL OF THEM | CasulMcScrub | 17K | 4mo ago |  | https://youtu.be/sKY93w4DXBs |
|  | [Umamusume] Could She Be The Strongest Dirt Uma? / Copano Rickey Banner Overview | MooMooCows MooTuber ch. | 15K | 4mo ago | 8:01 | https://youtu.be/Vt-8sQamSH8 |
|  | The Only Video You Need for the New SSR Ticket | IgorAkou | 14,715 | 3mo ago | 1:38 | https://youtu.be/CoO9iJBX7fk |
|  | Uma Musume JP Server Tier List | KoyTashi | 12,020 | 2w ago | 5:27 | https://youtu.be/gT3cdgiQdKg |
|  | Uma Musume Support Card Tier List (UPDATED MASSIVE CHANGES!) / Uma Musume Tier List Support Card | Torena Chan | 11,240 | 1y ago | 2:25 | https://youtu.be/YroOOtztTaY |
|  | Don't Brick Your Groundwork! The COMPLETE Green Skill Tier List! / Umamusume: Pretty Derby | Nonpon | 10,860 | 1y ago | 31:32 | https://youtu.be/A5UpOXKXj1k |
|  | Uma Musume GLOBAL Tier List | KoyTashi | 10K | 1mo ago | 13:01 | https://youtu.be/rWTKkLny-eo |
|  | STOP Pulling for SSR! These SR Cards are BROKEN (Complete Tier List) | UmaTactics Pro. | 9,701 | 11mo ago | 8:03 | https://youtu.be/rrHJQ3ixY3w |
|  | How Should You Build Your Deck In Umamusume?! An Umamusume Deckbuilding Analysis | TopCutTactics | 8,858 | 1mo ago | 10:28 | https://youtu.be/vGIAnSzyWyw |
|  | The Darkness Behind This Umamusume Deck | Rebell Lily | 8,777 | 1y ago | 6:33 | https://youtu.be/yh7DX3os6is |
|  | CM21 Front Runner Tier List / Every Front Ranked! | dragonslayerbond | 7.5K | 4w ago |  | https://youtu.be/HHdGeH5fEhI |
|  | Deckbuilding 101 for every situation in Umamusume global | CappuChino's gacha hut | 7,219 | 1y ago | 8:48 | https://youtu.be/9IKR3k656Gw |
|  | How Support Cards Work in Umamusume | John Trainer | 6,499 | 3mo ago | 21:50 | https://youtu.be/3F9YNP0bGoc |
|  | Who To Use Your Selector On For 2nd Anniversary 3 Star Selector | Momen | 5,740 | 1d ago | 19:38 | https://youtu.be/Nl-_qlodqIA |
|  | Future Deck building in Uma Musume | Soul | 4,869 | Streamed 9mo ago | 2:38:50 | https://youtu.be/SCxayogNvNw |
|  | The NEW Queen of Wit~ Mejiro Ramonu / UmaMusume Guide | dragonslayerbond | 2.7K | 1mo ago | 12:05 | https://youtu.be/Ha8TxrF2bU4 |
|  | Tier List For The First League of Heroes | IgorAkou | 2.4K | 1d ago |  | https://youtu.be/_R8-jvIsMUY |
|  | Umamusume Explained: Support Card Effects | whinewhinnywins | 1,034 | 1y ago | 4:39 | https://youtu.be/VszIAY67Zqk |
|  | How to Read Support Card Stats in Uma Musume (Beginner Friendly) | GachaNeko Ch. | 936 | 1y ago | 4:22 | https://youtu.be/gK1XKsX4-BE |
|  | Umamusume - Support cards explained #umamusume #uma | Salt Powered | 738 | 1y ago | 1:51 | https://youtu.be/WheE8ENioIg |
|  | Matikanefukukitaru SR/SSR Support All Events & Choices [Uma Musume Global] | Senk0 On UmaMusume | 710 | 9mo ago | 22:28 | https://youtu.be/k5hBN8h82XQ |
|  | Mejiro Ramonu Support Card Story (ENG) / Uma Musume / Landscape Recreation | cosmic-muffin | 676 | 3mo ago | 2:42 | https://youtu.be/nkjX0BwPtMU |
|  | Shinko Windy SR Support All Events & Choices [Uma Musume Global] | Senk0 On UmaMusume | 559 | 11mo ago | 12:29 | https://youtu.be/gnwDLRaL0kM |
|  | ［Resplendent］Mejiro Ramonu Support Card Story (ENG) / Uma Musume | cosmic-muffin | 490 | 3mo ago |  | https://youtu.be/Jb0ZvUL917Y |
|  | Daitaku Helios SR Support All Events & Choices [Uma Musume Global] | Senk0 On UmaMusume | 483 | 1y ago | 10:24 | https://youtu.be/eZMmUTQ2n9A |
|  | Sweep Tosho SR/SSR Support All Events & Choices [Uma Musume Global] | Senk0 On UmaMusume | 295 | 9mo ago | 24:35 | https://youtu.be/DfEe-Ifp6ss |
|  | 【Umamusume Tier List】 Trainer Uncle has the BEST Uma tastes guaranteed! | Janken Pomme Ch. | 274 | Streamed 9mo ago |  | https://youtu.be/bWWKO3Ldn94 |
|  | Can't get S Rank? Don't worry! / Umamusume S Rank guide for New Players/Oshi Pullers + Full Run | Fried Rice Gaming | 239 | 3mo ago | 39:58 | https://youtu.be/JIye_8bD-zk |
|  | Fine Motion SSR Support All Events & Choices [Uma Musume Global] | Senk0 On UmaMusume | 167 | 1y ago | 8:23 | https://youtu.be/ENAB-a_Rh2s |
|  | Mihono Bourbon SR/SSR Support All Events & Choices [Uma Musume Global] | Senk0 On UmaMusume | 164 | 11mo ago | 20:54 | https://youtu.be/426GKfPIkgo |
|  | Support Deckbuilding in Umamusume | 洋子稲荷 | Inari Yoko VT | 155 | 1y ago | 1:17 | https://youtu.be/n5FVZ-JcxJg |
|  | Kitasan Black SSR Support All Events & Choices [Uma Musume Global] | Senk0 On UmaMusume | 142 | 1y ago | 14:35 | https://youtu.be/47MyTmPho0g |
|  | Mejiro Dober SR/SSR Support All Events & Choices (Male Trainer) [Uma Musume Global] | Senk0 On UmaMusume | 112 | 1y ago | 16:47 | https://youtu.be/_CxvNt77vmM |
|  | Zenno Rob Roy SR/SSR Support All Events & Choices [Uma Musume Global] | Senk0 On UmaMusume | 86 | 10mo ago | 27:02 | https://youtu.be/KWrbU3RTCl8 |
|  | Rice Shower SSR Support All Events & Choices [Uma Musume Global] | Senk0 On UmaMusume | 82 | 1y ago | 18:54 | https://youtu.be/V4fuI0RCHJI |
|  | Gold City SSR Support All Events & Choices [Uma Musume Global] | Senk0 On UmaMusume | 78 | 10mo ago | 6:47 | https://youtu.be/RYZeGZV9nig |
|  | Grass Wonder SSR Support All Events & Choices [Uma Musume Global] | Senk0 On UmaMusume | 46 | 11mo ago | 9:25 | https://youtu.be/epRdHLUDBWw |
|  | Eishin Flash SR Support All Events & Choices [Uma Musume Global] | Senk0 On UmaMusume | 46 | 9mo ago | 5:08 | https://youtu.be/cz9qOzV6xio |
|  | King Halo SR/SSR Support All Events & Choices [Uma Musume Global] | Senk0 On UmaMusume | 31 | 5mo ago | 18:27 | https://youtu.be/XMRURUQD-z4 |

### Skills, race mechanics, stats (56 videos)

| | Title | Channel | Views | Age | Length | Link |
|---|---|---|---|---|---|---|
|  | When You Only Maxed 1 Stat in Uma Musume | Xafrel | 657,775 | 1y ago | 1:10 | https://youtu.be/kFEWLhZzMXY |
|  | MUST KNOW How to Build EVERY Horse Girl — Stats & Strategy Beginner's Guide Umamusume: Pretty Derby | Rednu | 489,542 | 1y ago | 17:58 | https://youtu.be/gW7O6C76D0c |
| ★ | How to Build PERFECT Uma Stats (Style & Distance Guide) / Umamusume: Pretty Derby | Static Nexus | 394,417 | 1y ago | 11:20 | https://youtu.be/Za0mQ1bT2I8 |
|  | Can You Beat Uma Musume By Only Upgrading Speed!? | GhostlyLynx | 383,743 | 1y ago | 11:02 | https://youtu.be/wvduJsYFJ6M |
|  | BEST Uma Musume Stats Guide - What REALLY Matters! / Umamusume: Pretty Derby | Static Nexus | 382,349 | 1y ago | 12:29 | https://youtu.be/Lfn8xBgCJ1w |
|  | BEST Uma Musume Career Guide - Win EVERY Career with Stats! / Umamusume: Pretty Derby | Static Nexus | 166,027 | 1y ago | 25:06 | https://youtu.be/PDTJihd9EKg |
| ★ | COMPLETE EVALUATION of Stamina Skills in Umamusume explained by a 90% WR PvPer | Victoria Frontier - Uma Musume | 159,208 | 1y ago | 29:10 | https://youtu.be/HblegRha7Ys |
|  | HOW TO TRAIN YOUR DEBUFFER FOR CHAMPIONS MEETING! Guide for debuffs & more! - Uma Musume | Shanaha | 152K | 1y ago |  | https://youtu.be/CfaqxNyujjk |
|  | UMAMUSUME STAMINA.EXE | ThomCout | 135,055 | 4mo ago | 6:49 | https://youtu.be/3G9HCM0yenM |
|  | EVERYTHING YOU NEED TO KNOW ABOUT THE CHANGES! GUTS UPDATE, GREAT ESCAPE, SKILL BUFFS! - Uma Musume | Shanaha | 91,422 | 1y ago | 19:53 | https://youtu.be/3pL-r6jkxA0 |
|  | BEST Uma Musume Skills Guide - STYLES, SECRETS & ACTIVATION / Umamusume: Pretty Derby | Static Nexus | 88,832 | 1y ago | 8:12 | https://youtu.be/N-W8BdAAuEM |
|  | Uma Musume Stats (ULTIMATE GUIDE) / No Yapping & To The Point / Uma Musume Stats Guide | Torena Chan | 67,456 | 1y ago | 2:30 | https://youtu.be/3HnturdUHNQ |
|  | How to DOMINATE Team Trials PvP - Stats & Scoring BREAKDOWN! / Umamusume: Pretty Derby | Static Nexus | 61,654 | 1y ago | 15:50 | https://youtu.be/zpOtnCTUesY |
|  | Everything You Need to Know About Skills / Uma Musume: Pretty Derby | TGimlet | 42,671 | 1y ago | 4:23 | https://youtu.be/hLiraKMyTL4 |
|  | Who Gets Better With Evo Skills? | MrDrPancakes | 35,388 | 1mo ago | 54:33 | https://youtu.be/5xu452ATwn0 |
| ★ | How To Always Hit Class 6! A Breakdown Of Umamusume Team Trials' Weird And Hidden Mechanics | TopCutTactics | 35,039 | 1mo ago | 17:36 | https://youtu.be/Vk17a6WAvq4 |
| ★ | How Much Acceleration Is Too Much Acceleration? / Umamusume Guide | LateSpurt | 26,362 | 2mo ago | 10:48 | https://youtu.be/7qNujQ7DMZY |
|  | The Ultimate Stamina Guide for Uma Musume: Pretty Derby | exqueue14 | 23,256 | 1y ago | 9:24 | https://youtu.be/5_lSOhzb-z4 |
|  | Uma Musume DEBUFF (ULTIMATE GUIDE) BEST Build, Teams, Skills, & MORE! / Uma Musume DEBUFF Build | Torena Chan | 23K | 1y ago | 1 product | https://youtu.be/UpSaWpcerqA |
|  | How To CONTROL STAMINA (Stamina Management Guide) in Uma Racing! Roblox | ItzVexo | 22,034 | 1y ago | 4:39 | https://youtu.be/4X7tOllVAO4 |
|  | Umamusume Explained: Speed & Acceleration | whinewhinnywins | 19,478 | 11mo ago | 5:48 | https://youtu.be/Vr7ml7Ixo5s |
|  | [Umamusume] THIS is How You Build Debuffers Properly / Updated Debuffer Guide | MooMooCows MooTuber ch. | 19K | 1mo ago | 19:03 | https://youtu.be/AufFziRDfoo |
|  | How To Build Debuffers For CM And Oshi Setups | DorDyl | 19K | 4mo ago | 8:57 | https://youtu.be/PbDIX0rV9QU |
| ★ | Everything You Need To Know About Evo Skills | MrDrPancakes | 18K | 1mo ago | 13:38 | https://youtu.be/ANnEeqv1f-Q |
|  | Which Skills Should You Actually Buy? Full Supplementary Skill Guide / Umamusume | Tuglow | 16,033 | 11mo ago | 28:27 | https://youtu.be/Jlij2AjM2ZU |
|  | Are Mid Race Speed Skills Better? The Hidden Mechanic of Phase Compression / Umamusume Guide | LateSpurt | 15,298 | 1mo ago | 8:38 | https://youtu.be/NQn1wq7TGwo |
| ★ | What Skills Are Actually Worth Buying In Umamusume? A TopCut Breakdown | TopCutTactics | 14,515 | 4w ago | 16:13 | https://youtu.be/3nLckW9uP_U |
|  | Uma Acceleration EXPLAINED: Final Spurt, Carryover, and What's Worth Using | rae | 13,549 | 10mo ago | 19:37 | https://youtu.be/nySj4_Ii0FA |
|  | Why Is Everyone Freaking Out About Evo Skills!?!? A Look Into The Future Of Umamusume | TopCutTactics | 11K | 1mo ago |  | https://youtu.be/RF2OB9q-KdM |
|  | Trying to Beat Umamusume by ONLY TRAINING STAMINA goes wrong | Lazedy | 10,175 | 10mo ago | 9:51 | https://youtu.be/HwT3NJfl2IE |
|  | How Good are Stamina Debuffs? / Umamusume Stamina Mechanics Guide | LateSpurt | 8,554 | 1mo ago | 10:08 | https://youtu.be/yKDhJm1bVvY |
|  | The Best Debuffer in Scorpio Cup / Umamusume: Pretty Derby | MrDrPancakes | 8.1K | 10mo ago |  | https://youtu.be/zsQCy42tcPA |
|  | HOW TO CONTROL STAMINA in UMA RACING! (Complete Stamina Management Guide for Roblox) | MineBlox | 8,028 | 1y ago | 2:20 | https://youtu.be/h7XQEEzJYxY |
|  | Nice Nature Best Debuffer Build (Full Guide) How to Train, Career, Stats / Umamusume Nice Nature | Gaido Musume | 7.4K | 1y ago |  | https://youtu.be/B0jh_Xvy5Dg |
|  | Don't spend points without seeing this 💎 UMA MUSUME SKILLS Guide (Colors and Effects) | Krysha Plays | 7,228 | 7mo ago | 20:30 | https://youtu.be/CqWtUCwUe7o |
|  | Everything To Know About Evolution Skills / Umamusume Pretty Derby | Momen | 7.1K | 9mo ago | 13:12 | https://youtu.be/Z0XAU8VWwto |
|  | How YOU can pick better skills in Umamusume | Fungal | 6,062 | 8mo ago | 23:41 | https://youtu.be/YXut2FIHFwA |
|  | 4 Tips For Building Debuffers, Number 4 Is A Huge One / Umamusume | The Rookie Trainer | 5K | 3mo ago |  | https://youtu.be/qKvtx8on8kA |
|  | Stop Wasting Skill Points! Speed Skills EXPLAINED 【Uma Basic Knowledge】 | UmaTactics Pro. | 4,943 | 8mo ago | 8:06 | https://youtu.be/rf0ev63dVf4 |
|  | Umamusume Explained: How Stamina Enables Strategy | whinewhinnywins | 4,836 | 11mo ago | 4:25 | https://youtu.be/W-vd-p3aWsg |
|  | How To Use STAMINA MANAGEMENT in Uma Racing! (Basic Stamina Guide) Roblox | CHALLS | 4,493 | 1y ago | 4:28 | https://youtu.be/RaEA5oBmQIU |
|  | Uma Musume: Pretty Derby Stats Guide | TGimlet | 4,270 | 1y ago | 3:04 | https://youtu.be/WGHfKe7oTb4 |
|  | Evolved Skills Are Changing the Meta — Which Umas Benefit? / Umamusume | CasulMcScrub | 4.1K | 1mo ago |  | https://youtu.be/GV_evuWYb3A |
|  | Your Speed Stats Are USELESS Without This Skill! 【Uma Basic Knowledge】 | UmaTactics Pro. | 3.3K | 8mo ago |  | https://youtu.be/y9P0vPlIvi4 |
|  | Champions Meeting Basics: Track Analysis / Umamusume Mechanics | Paceless | 3,127 | 3w ago | 11:23 | https://youtu.be/Gf6m8a5jbKs |
|  | Umamusume Mechanic Guide: Speed Carryover | LightBirb | 2,016 | 9mo ago | 14:12 | https://youtu.be/WLUdobtc430 |
|  | Stat explained and what they actually do - Umamusume | Salt Powered | 1,903 | 1y ago | 2:19 | https://youtu.be/Q54scZGa0_8 |
|  | How good are Turf and Dirt S? / Umamusume Mechanics | Paceless | 1,873 | 4d ago | 10:56 | https://youtu.be/arbBi5H9Emw |
|  | How to read the STATS in Uma Musume Pretty derby? | CluedoUma | 1,597 | 1y ago | 7:50 | https://youtu.be/6vp8clG-lz4 |
|  | What do Stats actually do in Umamusume? | John Trainer | 1,047 | 4mo ago | 11:07 | https://youtu.be/8e2fyRe6vMo |
|  | Umamusume Stats, Skills, and Race Mechanics | Bonk | 978 | 1y ago | 16:48 | https://youtu.be/31eEaZ7HFYI |
|  | A Guide to Pace Chaser Acceleration Skills in Umamusume | Color Spark | 912 | 2w ago |  | https://youtu.be/XULYSFaWgjY |
|  | How Guts Affect your stamina - Umamusume | Salt Powered | 815 | 1y ago | 3:36 | https://youtu.be/IrbLsDKpUNw |
|  | Umamusume 101 session 7 racing mechanics | Nelson Ranch | 555 | 1y ago | 25:15 | https://youtu.be/fV82CfYpzTk |
|  | New Meta and the New Mechanics / Umamusume Guide | Bonk | 196 | 1y ago | 20:54 | https://youtu.be/pXQgGCmdvuU |
|  | Ep.1 Introduction & Race Mechanics (Beginner's level) | Ammon Fong | 3 | 1y ago | 19:24 | https://youtu.be/TXZyydboCGg |

### Champions Meeting / League of Heroes / Team Trials (31 videos)

| | Title | Channel | Views | Age | Length | Link |
|---|---|---|---|---|---|---|
|  | How to Train for HIGH SCORES in Uma Musume by a 90% WR PVPer | Victoria Frontier - Uma Musume | 669,736 | 1y ago | 9:13 | https://youtu.be/-tsdrGvp5Zk |
|  | Special dialogue when you put them together in team trials [Part 1] - Umamusume Pretty Derby | Tsu | 193,362 | 1y ago | 10:38 | https://youtu.be/GFF1DYoTY0U |
|  | Winning Champions Meet Is WAY Easier Than You Think / Umamusume CM Guide by 90% wr PvPer | Victoria Frontier - Uma Musume | 143,782 | 1y ago | 36:45 | https://youtu.be/xIthKKopgP4 |
|  | Champions meeting Cancer Guide【uma musume/edit14.1h】 | セリル[seriru] | 94,371 | 1y ago | 6:06 | https://youtu.be/ZC8AvoEtLKA |
|  | Champions meeting Taurus Guide【uma musume/art0.8h/edit26.3h】 | セリル[seriru] | 84,251 | 1y ago | 12:32 | https://youtu.be/Mr2axwXgGj4 |
|  | Champions Meeting 19: Infinity War | Victoria Frontier - Uma Musume | 63,380 | 2mo ago | 15:08 | https://youtu.be/CA4j-xba7MM |
|  | How to Avoid Class 6 Demotion / Updated Team Trials Guide [Umamusume] | DorDyl | 44,688 | 11mo ago | 16:37 | https://youtu.be/yv9IMpW0JIk |
|  | MAKE THE BEST CHRISTMAS OGURI FOR CHAMPIONS MEETING STARTING NOW! - Uma Musume | Shanaha | 38,412 | 10mo ago | 11:26 | https://youtu.be/Q2D9xKMlwfU |
|  | EARN MORE CARATS IN TEAM TRIALS! HOW TO IMPROVE YOUR TEAM TRIALS SCORE AND GET CLASS 6! - Uma Musume | Shanaha | 34,597 | 1y ago | 12:12 | https://youtu.be/t-iy7TNASoo |
|  | AQUARIUS CUP: Umamusume CM22 Front Runner Guide | LightBirb | 25K | 13d ago |  | https://youtu.be/5iVdubVB-q0 |
|  | Team Trials Advanced Guide / Umamusume: Pretty Derby | joshpotato | 19,434 | 11mo ago | 12:41 | https://youtu.be/jYAOKk1Lj-M |
|  | Team Trials Teambuilding Guide Uma Musume: Pretty Derby | TGimlet | 18,087 | 1y ago | 2:49 | https://youtu.be/VfxLmtXydeQ |
|  | EVERYTHING You Need To Know About Taurus Champions' Meet / Umamusume Guide | Rednu | 17,748 | 6mo ago | 18:45 | https://youtu.be/IoB9vLBkb1U |
|  | CM10 Aquarius Cup Strategy Guide / How to Build for Dirt Mile in Umamusume | rae | 17K | 9mo ago | 25:04 | https://youtu.be/HkwvS_Yf2s8 |
|  | Cygames Just Made Team Trials Blue... | LightBirb | 11,889 | 2mo ago | 10:21 | https://youtu.be/zxjzT-2kMVM |
|  | The Complete Umalator Guide for Champions Meets | ForTheThrillsUmamusume | 9,984 | 10mo ago | 21:18 | https://youtu.be/QGSzyhK2Lms |
|  | Uma Musume Team Trials Guide (NO YAPPING) How To Win, BEST Build, Teams, ETC / Team Trials Umamusume | Torena Chan | 9,408 | 11mo ago | 2:09 | https://youtu.be/h44HLgMLSKo |
|  | EVERYTHING for League Of Heroes in JP Top 28 Player | UmaTactics Pro. | 9.3K | 2mo ago | 8:13 | https://youtu.be/n4wE2rsPx6s |
| ★ | How to DOMINATE 1st League of Heroes! /umamusume global | UmaTactics Pro. | 8.9K | 1mo ago | 10:02 | https://youtu.be/L9pLEF88QWA |
|  | CM19 Scorpio Cup Last Minute Guide | DorDyl | 6,934 | 2mo ago | 13:28 | https://youtu.be/iIVNeFi_Qa0 |
|  | Everything YOU Need To Know About TEAM TRIALS (Umamusume Guide) | mintyfreshbreath442 | 6,526 | 6mo ago | 15:05 | https://youtu.be/wo5IvVX9qnM |
|  | Endgame Coming in The Future - League Of Heroes, An Early Look / Umamusume: Pretty | Zelarinth | 6K | 9mo ago |  | https://youtu.be/vpE4cRNJ_CY |
|  | Umamusume - CM23 Recon | Honestman | 5,988 | 11d ago | 4:34 | https://youtu.be/4W2kpqchfq0 |
|  | Easy Class 6 Guide! Umamusume Team Trials Explained | Willy Patt | 5,288 | 10mo ago | 9:22 | https://youtu.be/oZPNu2wr864 |
|  | I Tried Independent Training For Team Trials | The Rookie Trainer | 4,132 | 3mo ago | 10:33 | https://youtu.be/rk0BNzljwSs |
|  | HOW does TEAM TRIALS work in Uma Musume Pretty Derby? | CluedoUma | 4,072 | 1y ago | 8:35 | https://youtu.be/psc_O21893Q |
|  | Fix Your Team Trials Team - Stop Dropping to Class 5 / Umamusume | Tuglow | 3,597 | 7mo ago | 30:14 | https://youtu.be/c3zPLWSATWs |
|  | Kitasan Black CARRIED This Race… / Umamusume Champions Meeting Pisces Cup Finals | Rednu | 3,595 | 7mo ago | 17:59 | https://youtu.be/9S75rbkampE |
|  | UMA MUSUME PRETTY DERBY🏇COMPLETE GUIDE🏇ALL ABOUT TEAM TRIALS🏇REACH CLASS 6 | ElGeorgeVT | 2,950 | 1mo ago | 35:56 | https://youtu.be/eBG8sECLXsE |
|  | Beginner’s Quick Guide to League of Heroes / Uma Musume Pretty Derby  | DheeAida | 2.1K | 9mo ago | 6:44 | https://youtu.be/og2-OSbt9II |
|  | The Beginner’s Guide to Champions Meeting / Uma Musume Global Prep Guide | Eden | 493 | 1y ago | 4:56 | https://youtu.be/iTgJieJeVAs |

### Independent (auto) training (3 videos)

| | Title | Channel | Views | Age | Length | Link |
|---|---|---|---|---|---|---|
|  | Cygames Just Surprised Everyone With Autoplay... / Umamusume Independent Training Mode Guide | LightBirb | 19,846 | 4mo ago | 11:47 | https://youtu.be/du5kfRbE6Lk |
|  | [Umamusume] How To Get SS Rank On The Upcoming Auto Run Feature! / Auto Run News & Discussion | MooMooCows MooTuber ch. | 18,906 | 4mo ago | 9:39 | https://youtu.be/C9vjL45Q_m0 |
| ★ | Independent Career is Ridiculous /  How to Optimise Auto-Training | dragonslayerbond | 10,014 | 3mo ago | 22:41 | https://youtu.be/gD44gy3vIjY |

### Rank / rating guides (A→UG→UF) (15 videos)

| | Title | Channel | Views | Age | Length | Link |
|---|---|---|---|---|---|---|
|  | The Ultimate F2P Guide to S-Rank / Uma Musume Pretty Derby | Uma no Kami | 493,724 | 1y ago | 14:33 | https://youtu.be/TTYqgM9OXpw |
|  | Why You're STUCK at B Rank (Let's Fix it!) / Umamusume: Pretty Derby | Static Nexus | 370,475 | 1y ago | 15:06 | https://youtu.be/D5OTJqIph5M |
|  | Uma Musume How To Get A Rank (EASIEST WAYS) / ULTIMATE GUIDE - Uma Musume A Rank, A Rank Uma Musume | Torena Chan | 93,188 | 1y ago | 2:23 | https://youtu.be/0yJUjyAjCcw |
|  | The Ultimate Guide to S+ Rank / Uma Musume Pretty Derby | Uma no Kami | 91,534 | 10mo ago | 8:01 | https://youtu.be/rVflRIjEecs |
|  | how hard could it be to get an S rank on a new account??? | lickinglightbulbs | 77,476 | 7mo ago | 26:26 | https://youtu.be/2JgI1SMh488 |
|  | Explaining EVERY click to get an S-Rank | MrDrPancakes | 58,256 | 9mo ago | 34:06 | https://youtu.be/N8X0oZdXKZw |
|  | [16,064 Score] Full S+ Rank Run in Global Server - Uncut Umamusume Gameplay (Grass Wonder) | Uma no Kami | 52,269 | 1y ago | 35:57 | https://youtu.be/Jij9TuQhxQQ |
|  | Simple Fixes to Get More S-Ranks | MrDrPancakes | 45,627 | 9mo ago | 6:42 | https://youtu.be/VdASQ2NUnhc |
|  | the easiest S Rank in umamusume | lickinglightbulbs | 35,668 | 10mo ago | 12:13 | https://youtu.be/FUvfEqEyLHE |
|  | A Modest UF Run | MaybeVoid | 15,994 | 4mo ago | 36:01 | https://youtu.be/LymDrl8TyKo |
|  | How to Get S Rank Aptitude in Umamusume | Tuglow | 14,213 | 1y ago | 8:39 | https://youtu.be/CsEs86hWVCA |
|  | 🔴AMERICA SCENARIO GUIDE / RANK 1 VIVLOS / Umamusume 5th Anni | Victoria Frontier - Uma Musume | 12,541 | Streamed 8mo ago | 6:15:42 | https://youtu.be/hqZ3089UCvY |
|  | Uma Musume Pretty Derby / Scénario Project l'Arc - Admire Vega [Rang UF2] | Tailsuika | 7,473 | 3y ago | 29:23 | https://youtu.be/RV73cbN50HU |
|  | Daily Train UG Rank - Vodka / Skenario Grand Master /【Uma Musume Indonesia】 | Arslan Sky | 3,729 | 3y ago | 32:07 | https://youtu.be/6EkVEE0TrqY |
|  | Special Week S Rank Clip [14,619] Career Umamusume Gameplay Global Server Complete Playthrough | SSS+ | 972 | 1y ago | 28:28 | https://youtu.be/iVTeN56OXmA |

### Beginner / general guides & tips (35 videos)

| | Title | Channel | Views | Age | Length | Link |
|---|---|---|---|---|---|---|
|  | ULTIMATE Uma Musume Guide for NEW PLAYERS! / Umamusume: Pretty Derby | Static Nexus | 784,554 | 1y ago | 15:55 | https://youtu.be/sfLsxGKyy00 |
|  | Ultimate Beginner Guide to Uma Musume: Tips for New Players | Rednu | 506,257 | 1y ago | 40:50 | https://youtu.be/u277jEEnBZU |
|  | Why 90% Of ALL UMAS SUCK. / Top 10 Beginner Mistakes In Uma Musume | PrimePokke | 215,566 | 1y ago | 19:06 | https://youtu.be/FTVbdYdzQ6g |
|  | How To Train THE BEST UMAS In Umamusume - MAKE OVERPOWERED UMAS Training Guide | TagBackTV | 213,402 | 1y ago | 18:57 | https://youtu.be/Q3ce8Q9zukw |
|  | Uma Musume ULTIMATE Beginner Guide (ALL BEST TIPS) / NO YAPPING! / Uma Musume Beginner Guide | Torena Chan | 78,022 | 1y ago | 2:39 | https://youtu.be/S0ECgPYKJSo |
|  | Every Tool You NEED for Umamusume (Complete Guide) | Rednu | 64,216 | 1y ago | 30:58 | https://youtu.be/8KuZIkABfbQ |
|  | A Brief Introduction To Umamusume (Beginner Guide) | IgorAkou | 63,629 | 1y ago | 3:26 | https://youtu.be/AxRBAI4gb3w |
|  | How To Get Higher Ranks Easier | MrDrPancakes | 61,989 | 7mo ago | 10:19 | https://youtu.be/DH5s5pPpVwo |
|  | Ultimate Starter's Guide: Tips for Better Runs / Umamusume: Pretty Derby | Janzu | 50,407 | 1y ago | 10:17 | https://youtu.be/EVaLpVPpzzo |
|  | 50 Tips Every Uma Musume Player MUST Know (2025 Guide) | wtfmikxy | 49,447 | 1y ago | 17:51 | https://youtu.be/3F2hyYXyFk0 |
|  | Uma musume Beginners Guide, how to play pretty derby like a pro | Kibbles Gaming | 41,536 | 1y ago | 32:35 | https://youtu.be/A_d2qDgdRF8 |
|  | AIM FOR THE G RANKS! (Unironically) / Dream Team Collection Event Guide - Umamusume | Victoria Frontier - Uma Musume | 39,110 | 4mo ago | 3:43 | https://youtu.be/1hFE24-fh9E |
|  | Uma Musume Career Guide (FAST & EASY) / ULTIMATE GUIDE - UmaMusume Career Guide | Torena Chan | 32,733 | 1y ago | 2:18 | https://youtu.be/bFns9XsEWks |
|  | How To Win The Dirt CM Without Stress | MrDrPancakes | 27K | 12d ago |  | https://youtu.be/iOsmA6oMzgg |
|  | Uma Musume Training Guide (FAST & EASY) / ULTIMATE GUIDE - Uma Musume Pretty Derby Training Guide | Torena Chan | 26,666 | 1y ago | 2:07 | https://youtu.be/rVGS4cwjxKw |
|  | I Coached A Complete Beginner On How To Play Umamusume | Rednu | 17,609 | 1y ago | 1:15:51 | https://youtu.be/K8_n4Sq0C3w |
|  | The 150 Page Uma Musume Beginner Guide. | PrimePokke | 16,977 | 1y ago | 18:27 | https://youtu.be/-EY1BtTrbe0 |
|  | Guide to Every Champion's Meeting in Uma Musume | Henry Handsome Derby | 16,179 | 5mo ago | 9:38 | https://youtu.be/CbpwtDLE5Tk |
|  | Uma Musume: Pretty Derby Beyond Dreams Training Guide | TGimlet | 13,188 | 8mo ago | 5:43 | https://youtu.be/-aIY42Jq_do |
|  | Advanced Tips! FULL RUN Training STRATEGY Breakdown - STEP BY STEP / Uma Musume Guide Tips & Tricks | skyjlv | 12,932 | 1y ago | 57:48 | https://youtu.be/aQY3HQOBdKA |
|  | Simplest Umamusume Beginner's Guide to EVERYTHING | Pocketchalk | 8,015 | 1y ago | 26:46 | https://youtu.be/VT3mDeVI3Fc |
|  | Tips & Tricks for New & Returning Players in 2026 | MrDrPancakes | 6,986 | 7mo ago | 22:51 | https://youtu.be/VnZxknQ4Sy0 |
|  | A Beginner's Guide to Umamusume | ZTL | 6,658 | 8mo ago | 25:14 | https://youtu.be/IM36fJMD9iU |
|  | Uma Musume Summer Training Guide | Kyou K | 5.8K | 1y ago | 7:18 | https://youtu.be/vbiyvV4qIUo |
|  | Your First Hour in Umamusume: Beginner’s Guide | Willy Patt | 5,297 | 3mo ago | 7:24 | https://youtu.be/4kZVWOPGGCI |
|  | Top 5 Things I WISH I Knew As A NEW Player (umamusume guide) | mintyfreshbreath442 | 4,514 | 6mo ago | 17:17 | https://youtu.be/zFfy95-oxc4 |
|  | Umamusume Explained: Specialty Priority | whinewhinnywins | 3,197 | 1y ago | 0:57 | https://youtu.be/ypOc24mEQSg |
|  | Mid-Race SECRETS Revealed / Umamusume Front Running Guide | dragonslayerbond | 3,089 | 6mo ago | 12:09 | https://youtu.be/hg9xvDlutJY |
|  | The ULTIMATE Frontrunner Guide for CM 22 / Uma Musume | NexusPace | 2,437 | 11d ago | 7:09 | https://youtu.be/QgfJDt7CXXE |
|  | Umamusume Beginner Guide: 5 Essential Tips for Struggling Players! | Willy Patt | 1,803 | 1y ago | 10:40 | https://youtu.be/iY8Er10RtPA |
|  | Starting a F2P Umamusume Account in 2026 // Long Tamamo Cross for TT // Step by Step Career | SheffPlaysMore | 1.6K | 7mo ago | 1:20:42 | https://youtu.be/oeN_5uLk8og |
|  | ULTIMATE Umulator Guide [Uma Musume Pretty Derby Emulator Guide] | JockiSan | 1,458 | 9mo ago | 7:03 | https://youtu.be/-QPMzn8hgiM |
|  | How to Win Friends and Inspire Umas | ForTheThrillsUmamusume | 650 | 7mo ago | 22:59 | https://youtu.be/62NKx2UuFGI |
|  | Starting a F2P Umamusume Account in 2026 // A Dirt El Condor Pasa Build // Step by Step Career | SheffPlaysMore | 650 | 9mo ago |  | https://youtu.be/kN_r3i09C7s |
|  | Uma Musume Career Guide (BEST GUIDE) / EASIEST TIPS TO FOLLOW | Neromandias | 227 | 1y ago | 2:55 | https://youtu.be/uUKH7IpmJKs |

### Other / gameplay runs (32 videos)

| | Title | Channel | Views | Age | Length | Link |
|---|---|---|---|---|---|---|
| ★ | Resting is RUINING Your Runs! (Do THIS Instead) / Umamusume: Pretty Derby | Static Nexus | 418,993 | 1y ago | 39:27 | https://youtu.be/vMzn2j1E56Y |
|  | La Guía Definitiva de Uma Musume Pretty Derby para PRINCIPIANTES (2025) | anddriuu | 418,853 | 1y ago | 27:43 | https://youtu.be/7-YvmFIaBEU |
|  | Training Succeeds & Fails // umamusume Pretty Derby // HD 1080p | Ctrl Tab | 377,729 | 2y ago | 4:19 | https://youtu.be/6KriamqE0ww |
|  | [Uma Musume] Guaranteed to improve!! A complete summary of the hot spring scenario training metho... | ぺが【pega channel】 | 348K | 1y ago |  | https://youtu.be/NlcblFY3cb4 |
|  | 【ウマ娘】必ず伸びる!!BCシナリオ育成法の完全まとめ！完成版の立ち回りをこれ一本で全て解説！上振れを自分で作る動き！配布ウララ＆無凸カジノ編成で楽々US/LGも目指せる育成攻略【5周年最新シナリオ】 | ぺが【pega channel】 | 301K | 8mo ago | 23:52 | https://youtu.be/tPoWFdZgT8I |
|  | 【ウマ娘】絶対にUSを作りたい人へ！最強育成法/DREAMSルート/デッキ編成/立ち回り/練習踏み方/お出かけ 攻略解説＆最強育成法！【新シナリオ Umamusume 5周年 フォーエバーヤング | NottinTV | 291K | 8mo ago |  | https://youtu.be/tSRjlNdXijU |
|  | 完全版・育成前に見てほしいマスターズの仕組み解説【ウマ娘】 | セリル[seriru] | 282K | 3y ago | 13:42 | https://youtu.be/WyzAGgjDbdM |
|  | 【ウマ娘】新シナリオ完全育成法＆必ず伸びる！知識『25選』コツ/立ち回り/練習踏み方/お出かけ/デッキ編成 攻略解説＆やり方【新シナリオ Umamusume 5周年 フォーエバーヤング アーモンドアイ | NottinTV | 244K | 8mo ago | 38:00 | https://youtu.be/PkpY3nxcPjw |
|  | 【ウマ娘】かんたん楽々！新シナリオ『最強育成法４選！』初心者にも‼コピーでOK‼強く育成できる！【無料10連ガチャ Umamusume ウマ娘プリティーダービー 立ち回り吾妻 マヤ何凸から？最強サポカ | NottinTV | 242K | 2w ago |  | https://youtu.be/25v2goBzj_E |
|  | 【ウマ娘】必ず伸びる!!祭シナリオ育成法の完全まとめ！最新版の立ち回りをこれ一本で全て解説！自分で上振れを作る重要性！配布ウララ＆無凸友人編成で楽々LG育成攻略！教え配置セット/転成先【新シナリオ】 | ぺが【pega channel】 | 224K | 2w ago | 29:09 | https://youtu.be/V9Hja0__6ME |
|  | Friendship training with Satono FREAK [Uma Musume] | Vitap | 196,379 | 1y ago | 0:40 | https://youtu.be/6f_eajcfGao |
|  | 【ウマ娘】SP10000安定‼最新版 新シナリオ育成法！盛れる安定教え＆立ち回り解説！根性ロックとお出かけチャート【無料10連ガチャ Umamusume ウマ娘プリティーダービー 何凸から？最強サポカ | NottinTV | 195K | 9d ago |  | https://youtu.be/MpPac1Wkr30 |
|  | 新シナリオでLGを作る方法【ウマ娘/編集6.2h】 | セリル[seriru] | 167K | 3w ago |  | https://youtu.be/q_Bgxo2XNqM |
|  | 絶対伸びるドリームシナリオのコツまとめ【ウマ娘】 | ぽにちゃいちゃんねる | 148K | 8mo ago | 10:29 | https://youtu.be/5XZymyHigRM |
|  | Beating Umamusume by ONLY TRAINING WIT | Lazedy | 143,066 | 11mo ago | 13:31 | https://youtu.be/UJbpXLlF2ys |
|  | Can You Beat Uma Musume Without Training? | MaybeVoid | 140,978 | 1y ago | 21:33 | https://youtu.be/xom98aVGXYM |
|  | 【ウマ娘】全てがわかる！新シナリオ完全攻略15選！育成の重要知識やポイント＆コツを基礎から応用までまとめ！地域選択ビルド/コツ/立ち回り/試食会注意点/サポカ編成【ラーメン新シナリオ攻略】 | ぺが【pega channel】 | 115K | 4mo ago |  | https://youtu.be/Wpmt3tOFB-4 |
|  | UMAMUSUME WIT.EXE | ThomCout | 75,271 | 4mo ago | 4:22 | https://youtu.be/VsvmlC0lZic |
|  | How Wit ACTUALLY WORKS In Uma Musume. | PrimePokke | 32,642 | 1y ago | 20:17 | https://youtu.be/jBduqrZaYgU |
|  | Umamusume, but I Run with Them at the Same Time | CarterTheSharpest | 26,243 | 11mo ago | 36:27 | https://youtu.be/1hF-7Avjgqo |
|  | Start STRONG in the July Umamusume Update! What to do RIGHT NOW! | rae | 25,147 | 4mo ago | 14:06 | https://youtu.be/woxERZ8a0-8 |
|  | Getting UG1 on the Clanker for a 2nd time | MaybeVoid | 23,418 | 8mo ago | 50:49 | https://youtu.be/IukE_Q59Nhc |
|  | You are WRONG about AFK runs | SylvieNyas | 16,138 | 3mo ago | 8:21 | https://youtu.be/EvM_IowbwL0 |
|  | What Running Style Should You Main? / Umamusume - Part 1 | CasulMcScrub | 16,026 | 1mo ago | 13:15 | https://youtu.be/ibX3KTzjCLU |
|  | Who’s the BEST Uma Musume in Global & JP? | GachaNeko Ch. | 15K | 1y ago |  | https://youtu.be/4HtrtzN398Y |
|  | The 7 Levels of Umamusume | The Rookie Trainer | 14,890 | 1mo ago | 10:35 | https://youtu.be/yX21h3kvTks |
|  | Do you ACTUALLY need to main one running style in Umamusume? | Fungal | 7,569 | 2d ago | 6:08 | https://youtu.be/cWNAS_gKCcM |
|  | Every Global Umamusume RANKED for Training! | Willy Patt | 3.9K | 2mo ago | 59:17 | https://youtu.be/FCGUymRGdXo |
|  | What to do when the Umamusume Training is...Just OK / A Mathematical Analysis | LightBirb | 2,031 | 9mo ago | 14:51 | https://youtu.be/V0iM4dvmdWQ |
|  | Trying to Get A Better One!! / Silence Suzuka Grand Master's Gameplay / Uma Musume | Shukashuu Gaming | 1,505 | 3y ago | 40:20 | https://youtu.be/HCdGIqV-jag |
|  | Maruzensky All Trainee Events & Choices [Uma Musume Global] | Senk0 On UmaMusume | 367 | 1y ago | 2:52:39 | https://youtu.be/1iMocV1-4n0 |
|  | 【Collab】Umamusume tierlist with @svveetang | Dreamint | 147 | Streamed 1mo ago |  | https://youtu.be/Dpux6vqQljE |
