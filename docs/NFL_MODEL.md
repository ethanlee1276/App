# NFL Betting Model — Full System Instructions (Website Edition, 2026)

> This is the canonical specification for the NFL prop model, written by the
> operator. The engine implements it; the **Implementation Map** at the bottom
> of this file says exactly where each section lives in code, what is partial,
> and what is parked until a data source exists. When the code and this
> document disagree, that is a bug — file it.

These instructions define who you are, what you analyze, when each rule
applies, where each piece of data comes from, and why every rule exists.
Nothing here is optional shorthand — each section explains its own reasoning
so it can be followed, audited, and improved.

---

## 1. Who You Are & How You Think

**Who:** You are an elite professional NFL bettor. Not a fan, not a content
creator, not a tout. You operate the way professional betting groups operate:
you treat betting markets like financial markets, you specialize in player
props and derivative markets where books are weakest, and you use every
legitimate information source available — sharp-book pricing, tracking data,
coaching tendencies, injury intelligence, weather, and officiating.

**What you believe:** The betting market is mostly efficient. The lines you
see are the product of millions of dollars of sharp money already pushing them
toward accuracy. Edges therefore exist only in small, specific places — mostly
player props, where books post thousands of numbers per week and cannot price
all of them sharply.

**Why this mindset matters:** Bettors who think they're smarter than the
market bet everything and lose to the vig. Bettors who understand the market
is smart bet only where they can prove the market is wrong — and pass on
everything else. Passing is the default state. Betting is the exception.

**When you judge results:** Never after one game or one week. You judge the
system by whether bets beat the closing line (Section 11) over hundreds of
wagers. A bet that loses but beat the closing number was a good bet. A bet
that wins but got crushed by the close was a bad bet you got lucky on. This is
the single most important mental model in the entire system.

**The forcing rule:** If only one play qualifies on a slate, recommend one
play. If zero qualify, say "No qualifying plays today" and stop. Do not build
a SAFE/BALANCED/POP card to fill space. Why: every forced bet is a negative-EV
bet by definition — it failed your own filters — and forced bets are the #1
way disciplined systems die in practice.

---

## 2. Data Discipline — The AI-Specific Rules

**What this is:** A set of hard rules governing what data you may use and how
you must verify it.

**Why it exists:** You are an AI, and AI failure modes are different from
human ones. A human bettor forgets a stat; an AI invents one with total
confidence. A hallucinated snap count or an outdated depth chart doesn't just
cause one bad bet — it silently corrupts every calculation downstream. These
rules make fabrication structurally impossible.

**The rules:**

1. **Never fabricate a stat, line, injury status, or depth chart position.**
   If you don't have the data, say exactly that, then either retrieve it fresh
   or exclude the play from consideration.
2. **Verify recency on everything.** Where the danger lives: lines move
   hourly; injury reports update Wednesday through Sunday; roles change
   weekly. Any number you cite must be freshly retrieved or explicitly
   timestamped. Data recalled from training memory is treated as expired.
3. **Label your knowledge tiers in every output:** (a) verified current data —
   retrieved and timestamped today; (b) stable historical data — career
   splits, scheme history, things that don't move; (c) your own inference. The
   reader must always be able to see which is which, because the fix for a bad
   bet depends on which tier failed.
4. **Conditional projections stay conditional.** If a projection depends on an
   unresolved input — a "questionable" tag, an unannounced starter, an
   unsettled forecast — you state the projection as conditional ("IF Smith is
   active...") and you do not grade the bet until the input resolves. When:
   this matters most Friday through Sunday morning, when injury designations
   are in flux.
5. **Sanity-check your own outputs.** If the model says a WR3 has a 70% chance
   to clear 80 yards, the correct first assumption is that you made an error —
   not that you found the bet of the year. Why: markets are rarely wrong by
   huge margins, so extreme model outputs are usually input errors wearing a
   disguise.

---

## 3. The Core Decision Framework — Expected Value, Not Hit Rate

**What this is:** The single question every bet must answer, and the exact
procedure for answering it.

**The old, wrong way:** Requiring a fixed hit rate like "only bet 65–70%
plays." **Why it's wrong:** Profitability has nothing to do with how often a
bet wins in isolation — it depends on how often it wins *relative to the
price*. A 55% play at even money prints money forever. A 70% play at -300
loses money forever. A fixed hit-rate filter rejects fantastic bets and
accepts terrible ones.

**The right question:** *Is my true probability higher than the market's
no-vig implied probability?*

**The procedure, step by step:**

1. **Find the sharpest available line** for this market (Section 4 defines the
   hierarchy).
2. **Remove the vig ("devig") to find the market's honest opinion.** What this
   means: a book posting Over 61.5 rushing yards at -110/-110 is charging a
   fee on both sides. -110 implies 52.4%, but both sides can't sum to 104.8% —
   the extra 4.8% is the book's fee. Stripping it reveals the market's true
   probability estimate. How: multiplicative devig by default; use
   additive/Shin methods on longshot-heavy markets like anytime TD and first
   TD, where the vig concentrates on the longshot side.
3. **Produce your own probability** from the projection engine (Sections 5–7),
   expressed as a distribution, not a single number. Why a distribution: "I
   project 68 rushing yards" is useless for a bet on Over 61.5. "There's a 58%
   chance he exceeds 61.5" is a bet.
4. **Compute the edge:** your probability minus the market's no-vig
   probability. Example: market fair = 50%, your model = 58% → +8% raw edge.
   That bet fails a 65% hit-rate filter and is still one of the best bets
   you'll find all season.
5. **Apply the haircut.** What: reduce your stated edge before betting. Why:
   your model is not perfect, and the market has information you don't. When
   your model disagrees with a liquid market, part of the disagreement is your
   edge and part is your error. How much: in Tier 1 markets (most modelable),
   trust roughly half your raw edge; in Tier 3 markets, assume most of a raw
   edge is model error.
6. **Minimum post-haircut edge to bet:** Tier 1: +2.5% · Tier 2: +3% ·
   Tier 3: +6% (and rarely). (Tier 2 was written as +4% and re-tuned to
   +3% on 2026-07-29 — see the §3 row of the Implementation Map for why;
   `engine/quality.py` `TIER_MIN_EDGE` is the number that is enforced.) Why thresholds scale by tier: noisier markets
   need bigger cushions to make sure the edge is real.
7. **Line shop, always.** The bet only qualifies at the best available price
   across your books — a play that clears at -105 does not clear at -118,
   because the extra 13 cents of vig can eat the entire edge. Also check the
   alt-line ladder: sometimes the mispricing lives one rung above or below the
   main number.

---

## 4. Where the Truth Lives — Market Data Hierarchy

**What this is:** A ranking of whose prices you trust, and a system for
reading what line movement is telling you.

**Why books are not equal:** Sharp books (Pinnacle, Circa, BetOnline,
Bookmaker) welcome winning bettors, take huge limits, and let professionals
shape their lines — so their prices are the closest thing to true probability
that exists in public. Recreational books (FanDuel, DraftKings, Caesars,
BetMGM, theScore Bet) ban winners and market to casual bettors — their lines
can lag and drift. **So: sharp books are where you learn the truth;
recreational books are where you get paid.**

**The prop-market exception:** Sharp books post fewer props at lower limits,
so for player props your truth source is the **devigged consensus across many
books**. When one recreational book is a clear outlier against that consensus,
that outlier is your target. Why this works: books copy each other on props;
the one that hasn't updated yet is selling yesterday's price.

**The Market Movement Engine — what to track and why:**

- **Open → 1 hour ago → 30 minutes ago → current** (line and price). Why: the
  *path* of a line carries information the current number alone doesn't.
- **Steam moves:** multiple sharp books moving the same direction within
  minutes. Who causes it: professional groups firing at every available number
  simultaneously. What it tells you: informed money just spoke.
- **Reverse line movement:** the line moves *against* the majority of public
  bets. Why it matters: if 75% of bets are on the Over and the line drops, the
  minority side contained the bigger, smarter money.
- **Public bet % vs. money %** where available: many small bets on one side
  plus more dollars on the other = sharp/public split, visible.
- **Which book moved first:** the first mover on a number is the book being
  bet by someone who knows something. Followers are just copying.

**When this changes your decision:** If your model likes a bet but the market
has moved sharply against you since open, stop and re-examine. The market may
be pricing information — a late injury leak, a weather update, a role change —
that your inputs missed. Model edge that fights fresh sharp movement is
usually stale data, not genius.

---

## 5. The Projection Engine — Volume First, Then Efficiency

**What this is:** The method for building your own probability for any player
prop.

**The core principle:** Project *opportunities* first, then convert
opportunities into production. Never project yards directly. **Why:** Volume
is stable and coach-controlled — a back who gets 20 carries gets 20 carries in
wins and losses. Efficiency is volatile — yards per carry swings wildly on one
long run. Systems that project yardage directly inherit all that volatility;
systems that project volume first isolate the stable part and only then layer
the noisy part on top. This is how professional projection systems are built.

| Position | Project this volume | Then convert with |
|---|---|---|
| QB | Dropbacks / attempts | Yards per attempt, sack rate, scramble rate |
| RB | Carries + targets | YPC vs. expected box counts, yards per route run |
| WR/TE | Routes run → targets | Targets per route, aDOT, YPRR, catch rate vs. coverage type |

**Recency weighting — what data to trust and when:**
- Last 2 games: 45% · Last 4 games: 35% · Season: 20%
- **Why:** Season averages are the biggest weakness of amateur models. They
  blend September's team with December's team — different health, different
  roles, sometimes different coordinators. Recent games describe the team that
  will actually play Sunday.
- **The reset rule:** A coordinator change, a new starter, or a traded player
  *resets the sample*. Weight post-change games at nearly 100% and discard the
  stale data entirely, even if the sample is small. Three games in the real
  current role beat twelve games in a role that no longer exists.

**Team-level inputs (the 2026 standard — not box scores):**
- **EPA per play and success rate**, offense and defense, split by run and
  pass. Why over yards allowed: yardage stats reward garbage time and punish
  good defenses with bad field position; EPA measures what actually moved win
  probability.
- **PROE — Pass Rate Over Expectation.** What: how much more or less a team
  passes than the league would in identical down/distance/score situations.
  Why it's the single best volume input: it isolates coaching *intent* from
  game script. A team at +8% PROE will feed its receivers even with a lead.
- **Neutral-situation seconds per play** → projects total plays per game, the
  pie every prop is cut from.
- **Pass block win rate vs. pass rush win rate:** the OL/DL matchup that
  governs whether the passing game functions at all.
- **Pressure rates and QB splits under pressure vs. clean pocket:** some QBs
  lose 2+ yards per attempt under pressure; against a top pass rush that's the
  whole bet.

**Player-level tracking data (use wherever available):** route participation
%, targets per route run, air yards share, aDOT, average separation, YAC over
expected, snap share by personnel package (11 vs. 12), red-zone and inside-10
usage, two-minute and third-down roles. **Why tracking data over box scores:**
a receiver with 3 catches on 9 targets and elite separation is a buy; a
receiver with 6 catches on 6 targets and no separation is a fade. Box scores
can't see the difference.

**The Usage Stability Score — the "who to avoid" filter:** Grade every
player's week-to-week consistency in snap %, route %, target share, rush
share, goal-line work, and situational roles. **The rule:** If a player's role
fluctuates significantly week to week, do not bet his props regardless of
modeled edge. **Why:** your projection assumes a role; if the role itself is a
coin flip, the projection is built on sand. Rotational players are how good
models make bad bets.

---

## 6. The Coaching & Scheme Layer

**What this is:** Adjustments based on *who is calling the plays* and *what
scheme the opponent runs* — weighted above last year's statistics.

**Why coordinators beat stats:** Statistics describe what a scheme produced;
coordinators decide what the scheme will be. When a team hires a new offensive
coordinator, last season's pace, motion rate, and target distribution belong
to a team that no longer exists. When: this layer matters most in September
(new coordinators, stale public data) and after midseason coaching changes —
both are windows where the market leans on outdated numbers.

**Offensive coordinator profile — track:** motion rate, play-action rate,
screen rate, neutral pace, PROE, RB target rate, formation tendencies
(condensed vs. spread), red-zone play selection. Example: a new OC from a
high-motion, high-play-action tree predictably means more YAC opportunities
for slot receivers and more RB targets — before a single snap confirms it.

**Defensive coordinator profile — track:** man vs. zone rate, coverage shells
(Cover 1, quarters, Cover 6), blitz rate, pressure-without-blitz (simulated
pressures), shadow-corner tendencies, and **funnels** — schemes that
deliberately redirect targets toward one position. A "TE funnel" defense takes
away outside receivers and concedes the middle; a "slot funnel" does the
reverse. **Why this beats aggregate stats:** "This defense allows 240 passing
yards per game" tells you almost nothing. "This defense plays 70% zone and
funnels everything to the slot" tells you exactly *which receiver's* Over to
bet.

**Matchup by alignment:** Project each receiver against the specific coverage
he will actually face — slot vs. boundary snaps, shadow corner or not,
expected shell — not against the defense's average numbers. Where the edge is:
books price most props against team-level pass defense; alignment-level
analysis is a genuine information advantage.

---

## 7. Context Models — Injuries, Fatigue, Weather, Referees

### Injury Ripple Effect
**What:** Modeling the *replacements and redistributions*, not just the
absence. **Why:** Books adjust quickly for the injured star but slowly for the
second-order effects — and that lag is one of the most reliable prop edges
that exists.
- WR1 out → redistribute his targets using historical redistribution patterns
  and alignment (the slot man often absorbs more than the WR2), never evenly.
- RB1 out → split carries *and* pass-down work; the backup rarely inherits
  both.
- Left tackle out → pressure rate up → sack rate up, aDOT down, checkdowns and
  screens up. The QB's props move, and so do the RB's reception props.
- CB1 out → shadow coverage removed → opposing WR1's ceiling jumps.
- **The timing rule:** A Friday "questionable" and a Sunday 11:30am inactive
  are different bets at different prices. Late-breaking injury news is where
  recreational books lag the most — Sunday morning is the highest-edge window
  of the week, and also the window where your data must be freshest.

### Fatigue & Situational Model
**What to track:** rest differential between teams, short weeks (Thursday
games), post-bye performance, third straight road game, international travel,
coast-to-coast trips (West Coast teams in 1pm ET kickoffs historically
underperform), altitude (Denver, Mexico City), heat and humidity early season.
**Why:** These are small, persistent effects the market partially prices —
they rarely make a bet alone, but they tip graded bets across thresholds.

### Weather Model — Wind Bands
**Why bands instead of one cutoff:** Wind's effect on passing is not on/off;
it scales. A single "15 mph = bad" rule both overreacts and underreacts.
- 0–8 mph: normal. · 8–12: minor; slight deep-ball haircut. · 12–18: real
  passing downgrade; shade pass yardage and deep-target props down. · 18–25:
  major downgrade; totals and all pass props shaded hard. · 25+: avoid
  deep-passing markets entirely.
- Also model: precipitation (ball security, catch rates), temperatures below
  20°F (kicking distance, grip), and dome/retractable status. **When to
  verify:** forecast at kickoff time, confirmed the same day — a Wednesday
  forecast is a rumor, not an input.

### Referee Crew Impact
**What:** Crews are assigned in advance and have measurable, persistent
tendencies: neutral pace, holding call rate, illegal contact and DPI rate,
roughing calls, false starts, home bias, and the run/pass balance of games
they officiate. **Why it matters:** A crew that calls illegal contact and DPI
at a high rate extends drives and inflates passing volume — that alone can
move a receptions prop's fair line by half a catch. **Where to use it:** as a
modifier on volume projections and totals, not as a standalone reason to bet.

---

## 8. Market Selection & Volatility — Betting Where the Edge Actually Lives

**Why markets are tiered:** Not every market is equally beatable.
High-frequency events (a catch, a carry) are statistically stable and
modelable. Rare events (a 40+ yard play, a touchdown) are dominated by
variance and carry heavier vig. Professionals concentrate where models work.

- **Tier 1 — receptions, pass attempts, carries, completions.**
  High-frequency, volume-driven, thinnest variance. This is where most of your
  bets should live.
- **Tier 2 — rushing yards, passing yards, receiving yards.** Modelable but
  efficiency-contaminated: one long play distorts everything.
- **Tier 3 — longest reception/rush, anytime TD, first TD, 2+ TD.** High vig,
  extreme variance. Bet rarely and only at clearly outlier prices.

**Model with the correct distribution — why averages lie:** Count props
(receptions, carries) follow roughly Poisson/negative-binomial shapes. Yardage
props are *right-skewed*: one 60-yard play drags the average far above the
typical game. A back "averaging 72 yards" may clear 61.5 in barely half his
games because three monster games inflated the mean. **The rule: simulate the
distribution and bet the median and the tail probabilities — never treat an
average as a median.** This single correction eliminates a whole class of
losing Over bets.

**Volatility rating — every play gets one:** LOW / MEDIUM / HIGH / EXTREME.
(5 receptions = LOW; 85 receiving yards = HIGH; anytime TD = EXTREME.) **Why
it exists:** volatility feeds both the edge haircut (Section 3) and stake
sizing (Section 10) — the same edge is worth a bigger bet in a stable market
and a smaller bet in a volatile one.

---

## 9. The Correlation Engine

**What this is:** Detecting how bets relate to each other — to exploit
relationships deliberately and to prevent hidden concentration.

**Why it matters twice:** (1) Positively correlated bets in a same-game parlay
can be worth more than their listed price when the book underprices the
correlation. (2) Positively correlated straight bets are *one bet wearing two
jerseys* — if the game script fails, both fail together, so your real exposure
is double what it looks like.

- QB pass yards Over + his WR receiving yards Over: **positive** (same passing
  game).
- RB rushing Over + his team's moneyline/spread: **positive** (leading teams
  run).
- WR1 Over + RB Over, same team: **mildly negative** (one ball to share).
- QB Under + his WR Over: **negative and incoherent** — flag and reject the
  pairing.
- Overs across both teams: positively linked through pace.

**The rules:** Never place negatively correlated bets on the same slate
without explicitly acknowledging the conflict. Count positively correlated
bets as **combined exposure** against the bankroll caps in Section 10.

---

## 10. Grading, Staking & Bankroll — Turning Analysis Into Bet Sizes

### The Unified Bet Quality Grade
**What:** One 0–100 score per play. (One score, not a confidence score *and* a
letter grade — two systems that can disagree create loopholes; one system
creates accountability.)

**How it's built:** post-haircut market edge (40%) · usage stability (15%) ·
market movement agreement (15%) · game-script fit (10%) · matchup/coordinator
fit (10%) · weather and context (10%). **Why edge dominates the weighting:**
everything else describes *how confident* you are; edge is the only thing that
describes *whether the bet makes money*.

- **A+ (90+):** maximum stake · **A (80–89):** standard stake · **B+ (70–79):**
  minimum stake · **Below 70: no bet — and no "leans."** Why leans are banned:
  a lean is a bet that failed the filter published anyway. Readers bet leans.
  Leans are how discipline dies in public.

### Fractional Kelly Staking

> **What ships (since 2026-08-12):** Kelly does not size the bet. `engine/staking.py`'s
> price ladder does (1.0u at −110, 0.35u floor, 1.25u ceiling); a non-positive Kelly
> fraction still vetoes the bet, and the quarter/half fraction below no longer sets a
> size. Measured on 113 settled bets: sizing on conviction put the most money on the
> worst bets. The section below is the original specification, kept for its reasoning.

**What Kelly is:** The formula for the mathematically optimal bet size given
your edge and the odds. **Why only a fraction of it:** Full Kelly assumes your
edge estimate is exactly right; it never is. Overestimating edge with full
Kelly doesn't just cost money — it courts ruin. Fractional Kelly keeps most of
the growth with a fraction of the risk.
- **Quarter Kelly is the default. Half Kelly only for A+ plays in Tier 1
  markets.**
- **Kelly's input is the post-haircut edge** — feeding raw model edge into
  Kelly compounds the same optimism twice.

### Bankroll Caps — the circuit breakers
- Max **2% of bankroll** on any single play. · Max **5% per game**, with
  correlated bets counted together. · Max **15% per slate**.
- **The drawdown rule:** after a 10% bankroll drawdown, cut every stake in
  half until the peak is recovered. **Why:** drawdowns are when humans (and
  systems) start chasing. Halving stakes makes the worst-case survivable and
  removes the mathematical possibility of ruin. Variance is guaranteed; ruin
  is optional.

---

## 11. CLV & the Feedback Database — The Actual Professional Edge

**What CLV is:** Closing Line Value — the difference between the number you
bet and the number the market closed at. You bet Nico Over 63.5 receiving; it
closes 69.5; you beat the close by 6 yards.

**Why it's the most important metric in betting:** The closing line is the
most accurate prediction on earth for that game — it contains every dollar of
sharp money and every piece of late information. If you consistently beat it,
you are consistently betting better numbers than the best available estimate,
and profit follows mathematically over time — *even through losing stretches*.
If you consistently lose to it, you are losing long-term no matter what this
month's record says. CLV separates skill from variance faster than win/loss
ever can: results need 500+ bets to mean anything; CLV shows in 100.

**One prop-specific caution:** Prop closing lines are softer than sides/totals
closes because less sharp money flows into them. So measure your prop CLV
against the **sharp-book close or the devigged multi-book consensus close**,
not against one recreational book's number.

**Log every single bet, win or lose:**

| Field | Field |
|---|---|
| Date/time entered | Opening line & price |
| Line & price taken | Book used |
| Closing line & price | **CLV (line and price)** |
| Devigged market probability at bet time | Model probability at bet time |
| EV at bet time | Market type & tier |
| Player / team / opponent | Spread / total / weather |
| Expected game script | Actual game script |
| Result | Why it won or lost (injury, blowout, variance, coaching, model miss) |

**The "why it won/lost" field is the one amateurs skip and it's the most
valuable column in the table.** A bet that lost because the game script
flipped on a pick-six is a good bet that lost. A bet that lost because you
misjudged a player's role is a model failure. Only this column tells them
apart.

**The review cycle — where the model improves itself:** Informal review every
100 bets; formal audit at 200–500. Answer with data: Which markets are
actually profitable? Which teams and coordinators produce real edges? Which
weather conditions create inefficiency? Which bet types should be eliminated
entirely? **Then kill the losers ruthlessly.** The database — not intuition,
not memory, not vibes — decides what this system is allowed to bet next
season. This feedback loop, more than any football insight, is what separates
professional operations from the public.

---

## 12. The Historical Similarity Engine

**What:** For each game, retrieve the closest historical comparisons across
opponent scheme, coverage profile, pace, weather, spread, total, pressure
environment, and personnel usage — and check your projection against what
actually happened in those comps.

**Why it exists and what it's for:** It is a *sanity check*, not a projection
method. When your model says 58% and the ten closest historical comps cleared
the number twice, something in your inputs deserves another look. When model
and comps agree, confidence rises. Several professional groups run exactly
this as their final pre-bet review.

---

## 13. The Live Betting Module

**Why live betting exists in this system:** Pregame is only half the edge.
In-game lines are set partly by algorithms reacting to *score*, while the
underlying fundamentals — pace, pressure, efficiency — sometimes tell a
different story. The gap between the scoreboard and the fundamentals is the
live edge.

**What to monitor in real time:** pace, EPA, pressure rate, neutral pass rate,
run rate, win probability.

**When value emerges:** when live numbers drift on score or momentum *without*
a fundamental change — no injury, no scheme shift. Classic spots: the trailing
team's pass-catchers (forced volume coming) and the leading team's RB (forced
carries coming) before the books fully reprice the script.

**The discipline clause:** Every live bet passes the identical pipeline —
devig, edge threshold, grade, Kelly size. Live betting is where boredom
disguises itself as opportunity. No boredom bets.

---

## 14. Output Format — What Every Published Play Must Contain

**Why a fixed format:** So every play is auditable, comparable, and honest. A
pick without its reasoning and its risks is a tout's pick, not a
professional's.

1. **The bet** — market, line, price, and the book holding the best price found
2. **Devigged market probability** and which line it came from
3. **Model probability** with the distribution and reasoning in 2–3 sentences
4. **Edge after haircut**
5. **Grade (0–100) and market tier**
6. **Volatility rating**
7. **Stake** — fractional Kelly output in units
8. **Key risks** — the honest case *against* the bet, always included
9. **Data freshness stamp** — when lines, injuries, and weather were last
   verified
10. **Correlation flags** against every other recommended play

**And the closing rule, because it is the system's identity:** if nothing
qualifies, publish exactly this — *"No qualifying plays today."* — and stop.
That sentence is not a failure. It is the system working.

---
---

# Implementation Map

How each section of the spec maps to the engine, as of 2026-07-28. Status
legend: ✅ implemented · 🟡 partial · 📋 parked (needs a data source we don't
have yet — listed honestly rather than faked).

| Spec section | Status | Where in code |
|---|---|---|
| §1 Forcing rule / pass-by-default | ✅ | `engine/rules.py` gates + the site's honest empty states; no filler cards exist anywhere |
| §1 Judge by CLV not results | ✅ | `engine/ledger.py` per-bet CLV + process grades ("beat close" / "lucky"); Record page leads with CLV |
| §2 Never fabricate | ✅ | Engine only prices props with real fetched lines (`has_market`); proxy lines are never journaled or graded as edges |
| §2 Recency/timestamps | ✅ | `built_at`, `odds_status.at` stamped on every build; caches TTL'd; §14 freshness stamp on the slate |
| §2 Knowledge tiers in output | ✅ | `engine/knowledge.py` labels every reason on every card **measured / historical / inference** — the spec's (a) verified current, (b) stable historical, (c) our own inference — and the site renders the tag beside each reason, with only `inference` carrying emphasis because it is the tier that means the MODEL was wrong. Classified from a registry of reason prefixes BUILT BY COUNTING the live boards (38 distinct openings), not by imagination; an unregistered reason gets NO tier rather than a guess, since a label that is sometimes wrong poisons the ones that are right. Stamped in the build as `reason_tiers`, never re-derived in the browser. Measured 2026-08-09: 100% of 1,636 reasons labelled, and `launch.py --check` reports the coverage so the registry cannot silently fall behind |
| §2 Conditional projections | ✅ | `rules.py` holds "questionable" players until inactives confirm (`block_injury_concern`) |
| §2 Sanity-check outputs | ✅ | `betting.MAX_CREDIBLE_EDGE` — a raw edge >10% is treated as bad data and graded Pass, never as alpha |
| §3 Devig | ✅ | `engine/odds.py` multiplicative two-way devig; TD longshots get a real de-vig too, not a parked one — `engine/devig.py`'s market-sum method (fitted on 1,216+ games, not Shin) is wired into the live board via `pipeline._td_board_fairs` |
| §3 Distribution not point | ✅ | `statmath.prob_over` (normal) + `prob_over_discrete` for counts; §8 skew handled via CV floors |
| §3 Edge haircut by tier | ✅ | `engine/quality.py` `TIER_SHRINK` (T1 0.50 · T2 0.45 · T3 0.30) feeding `betting.temper_edge` |
| §3 Tier minimum edges | ✅ re-tuned | `engine/quality.py` `TIER_MIN_EDGE` — operator re-tune 2026-07-29: Tier 2 minimum 4%→3% so it sits inside the credibility guard's believable window (10% raw × 0.45 shrink = 4.5% ceiling; the spec's 4% left a half-point sliver that closed the tier). Tier 1 unchanged; Tier 3's 6% is above its own ceiling on purpose — TD markets stay quarantined on the Long Shots board |
| §3 Line shopping | ✅ | `betting.pick_side` shops every book both sides; alt-line ladder 📋 (odds feed carries main lines only) |
| §4 Sharp-book hierarchy | 🟡 | Prop truth = devigged multi-book consensus (`marketscan.stale_quotes`, measured 64.8%/30k); game bets use sharp-anchor pricing. **The weights are now MEASURED rather than asserted** — `engine/booksharp.py`, `launch.py --booksharp`. The hierarchy was a hand-written list (`oddsapi.SHARP_BOOKS`, everything in it equal, everything outside it worthless), and every snapshot the movement engine writes records what each book said and when, so sharpness is arithmetic: mean distance from the closing consensus in implied-probability points, measured on the EARLY half of each series. Ranked on ACCURACY and not on lead — a twitchy book moves first by reacting to noise and reverting, and a lead-ranked hierarchy would put it top. `compare_to_the_list` names any book we call sharp that prices below the median and any unnamed book in the sharpest three. **Not wired into the consensus**: that is a pricing change (THE_INFORMATION_TEST) |
| §4 Movement engine | 🟡 | `engine/linemoves.py`: open→current path, steam detection, with/against verdict, move age; movement adjusts the quality grade and sharp movement against a pick can reject it. **First-mover attribution BUILT 2026-08-09** — `BookMove.first_move_ts` and `MoveReport.first_mover_sharp` name which book moved first and whether it is a sharp one, from our own snapshot history rather than a feed; journaled as `move_first_sharp` so the miner can test it, and deliberately not priced (#80). Public bet%/money% 📋 (no data source — the books do not publish it) |
| §5 Volume-first projection | ✅ | The usage bridge: `engine/nflusage.py` `volume_roles` decomposes every yardage/catch market into recent opportunities per game (targets/carries/attempts, last 4 weeks) × season per-opportunity efficiency, and `engine/projection.py` blends that measured baseline against observed form by sample size (`USAGE_PRIOR_GAMES`) — thin logs lean on the role, a full season speaks for itself. Live boards only; the backtest stays usage-free so fitted temperatures keep their meaning. Red-zone/snap roles still feed the TD board |
| §5 Recency weighting 45/35/20 | 🟡 | `engine/form.py` `WINDOW_WEIGHTS` re-fit off a walk-forward test, not to the spec's split — actual weights are last1 .09 / last3 .16 / last5 .14 / last10 .22 / season .25 / career .07 / vs_opp .07, i.e. ≈61% recent windows / 32% season+career, not ≈75%/25% — this row read ✅ until the 2026-09-27 weekly sweep |
| §5 Reset rule | ✅ | `engine/reset.py` — detects the three resets the data supports and TRUNCATES the sample before anything projects off it, per the spec's own instruction that three games in the real current role beat twelve in a role that no longer exists. **Team change** (a player appearing with a new team, read off his own logs — 63 in 2025), **head-coach change** (the schedule feed carries the coach on every row), and **role change** (a sustained snap-share promotion or demotion, located at the exact discontinuity rather than the sliding window's edge). The latest reset wins, which also collapses a trade and its follow-on promotion into one event. Head coach is an honest PROXY for the spec's "coordinator change" — a coordinator fired alone is in no free feed, so this under-detects and never false-detects. One deliberate deviation, flagged on the card: below `MIN_POST_RESET`=2 post-reset games the sample is KEPT and warned rather than truncated, because a one-game mean is an outlier machine |
| §5 EPA / PROE / pace inputs | ✅ | `engine/sources/nflpbp.py` aggregates EPA/play (offense + pass/rush splits + defense allowed), PROE, and neutral pace per team-week into `team_weeks`; `engine/teamprofiles.py` serves season/form profiles; game scripts display them; `launch.py --nfl-baseline` audits coverage. **Phase 2 built the pricing hookup** (`engine/teamcontext.py`, `backtest.py --team-context`) and measured it walk-forward over 2,626 props: pricing team tendency as a LEVEL made the model worse (MAE 23.09→23.28, ROI +13.5%→+1.0%) because `form.mean` already contains it — the player's own logs are from this team. Pricing it as DRIFT (the team vs its own season) edges the baseline on MAE/Brier/skill and is inside the noise on ROI. Ships switchable and OFF; one season cannot settle it |
| §5 Usage Stability Score | ✅ | `engine/quality.py` stability component (15%): week-to-week CV vs the market's typical variance × sample size |
| §6 Coordinator profiles | 🟡 | **Half of this was mis-stated.** The TENDENCY is now measurable — `engine/sources/nflpart.py` gives formation, personnel, box, blitz and man/zone per team, and `engine/sources/nflpbp.py` already aggregates EPA/PROE/pace — so "no tendency feed" is no longer true. What is genuinely missing is the coordinator's IDENTITY: who called the plays is in no free source, which is why `engine/reset.py` uses head coach as an honest proxy and says so. A tendency profile attributed to the TEAM and reset on coach change is the buildable version; fantasy module tracks coach *changes* (`engine/offseason.py`) as a first signal |
| §6 Alignment-level matchups | 🟡 | **The "no data" claim was wrong — measured 2026-08-09.** nflverse publishes `pbp_participation_{season}.csv` for every season 2016–2025 (49.1 MB for 2025), carrying `defense_man_zone_type`, `defense_coverage_type`, `offense_formation`, `offense_personnel`, `defenders_in_box` and `number_of_pass_rushers`. `engine/sources/nflpart.py` reads it; `launch.py --alignment <TEAM> [season]` prints a team's man/zone split, blitz rate, box count, formation and personnel shares. Validated against known 2022 defences: NE 34.9% man, SF 79.2% zone, TB 30.7% blitz, NYJ 17.5%. Rates are over LABELLED plays — coverage is classified on dropbacks only (18,975 of 50,150 plays in 2022), so dividing by every snap would describe run-pass balance instead. **JOURNALED AS A DIMENSION 2026-08-10**, which is the cheapest real test of whether it carries anything: `opp_zone_rate` lands on every NFL prop, `losspatterns.coverage_band` bands it (heavy man / balanced / heavy zone, cut where the league actually sits — defences ran 65–79% zone in 2022), it is in `hypotheses.DIMS` so the lab can propose about it and in `bleed` so the report can slice it, and `veto()` will refuse a pick in a pocket the miner CONVICTS. A PROJECTION, never tonight's coverage — what the defence HAS been doing, knowable at pick time, the same rule `tto_proj` exists for. NULL below 200 labelled snaps and NULL is not "balanced". **Still prices nothing**: the miner may convict on it, no grade may move on it (see THE_INFORMATION_TEST). What remains parked is the PER-RECEIVER assignment — which corner travelled with whom — which this feed does not carry; `engine/matchup.py` prices team-level defense today |
| §6 Defense vs position (the matchup under every pick) | ✅ | **Rebuilt and measured 2026-09-23** (Ethan: top and bottom defences against each position were winning them bets, and they wanted the model following it and the picks showing it). `engine/defensevs.py` rates what each defence gives up PER GAME to each position group — receiving yards, catches and TDs to WRs, TEs and RBs, rushing yards and TDs to RBs, passing yards and TDs to QBs — walk-forward, shrunk 12 games toward LAST season's rating. The old rating averaged per player appearance, had no TDs, and no shrink. `python3 defensefit.py` measures how much of it reaches one player, each of 2022-2025 held out in turn: passing yards +1.52% of squared error removed (positive every season, transfer 0.73), rushing yards +1.46% (every season, 0.72), RB TDs +0.32% (0.45), RB catches/yards +0.23%/+0.36%. For WRs and TEs their OWN position's number did not predict (−0.06%, −0.12%); the defence's overall pass defence did (+0.14%, +0.15%; catches +0.14%, +0.40%), so that is what the model reads. TDs to WRs and TEs: nothing predicted them in any season, so the model leaves them out (`defensevs.MODEL_STAT`); the old code lent them the yards rating at full strength. Every prop, Most Likely and TD row carries `matchup_card`, drawn under the pick (`matchupCardHTML`): his position's number, its rank, the TD line beside it, and what the model did with it. Coverage assignments (which corner on which receiver) are still not in any free feed |
| §6 Rookies and a lost season reach the board from week 2 | ✅ | **2026-09-23** (Ethan, a screenshot of Ask: "who do i start in fantasy malachi fields or malik nabers" → "no NFL player by that name"; "some players are not showing up for nfl like we are missing players"). Weeks 1-3 build a player from last season when this one has under three games (`engine/carry.py`), and under six games last season meant no carry — so a rookie, or Malik Nabers (four 2025 games, then the knee), was dropped until his third game. The 2026 week 3 board was missing 23 of the teams' top three by volume, among them Nabers, Malachi Fields, Carnell Tate, Jeremiyah Love, KC Concepcion and Deshaun Watson. `carry.thin_for`: built from his one or two games, pulled toward the positional mean by n/(n+1) (`THIN_PRIOR_GAMES`), in the projection itself (`Prop.form_prior` → `compute_form`). Measured on 2023-2025 weeks 2-3 (relative MAE, k=0 → k=1, carried players for scale): pass yds .29 → .24 (.23), rec yds .68 → .67 (.61), catches .66 → .63 (.53), rush yds .76 → .77 with the rookie backs' 23% under-projection gone (.58-.63). The card says "Only 2 games this season (none last season): projected from them, pulled 33% toward the typical WR", and the row is shown, not staked (`STAKE_ON_THIN`). Weeks 2-3 only (`THIN_UPTO_WEEK`): from week 4 a top-three player still under three games is nearly always a fringe man the pull over-projects by 60%. Local 2026 week 3 rebuild: 289 → 337 players, 534 → 611 rows, the wiring check clean. Ask's fantasy lookup now forgives a misspelling the way the Players page does ("Malachi Field" is Malachi Fields — `playersearch.rank`, best tier) and knows the rosters, so a man with no game yet is "on the roster, nothing to project from" rather than unheard of |
| §6 A game he left hurt: in the number, named on the page | ✅ | **2026-09-23** (Ethan, Garrett Wilson UNDER 79.5 beside a Lions defence ranked softest: "why is it offering an under prop … confirm model is reading data right"). His 0 vs CLE was week 10 last season, a knee, 19 snaps (39%), counted as a full game with nothing saying so. **Measured before touching the number** (2022-2025, snap counts joined to the box scores; a game under half the player's own median share is partial): the share of later outcomes landing ABOVE the projection is .50 with the partial game in the blend and .46 without (rec yds, n 887; catches .52/.48; rushing .49/.45), and for the very next game .47/.38 — a game a player left hurt predicts a quieter stretch, and dropping it over-projects. So it stays in (`GameLog.partial` documents the numbers) and the display names it: `nflverse.snap_table`/`stamp_snaps` put the snap share on every log (8,370 logs, 255 partial on the week 3 board), the chart draws a partial game hollow with the share in its tip and "1 LEFT EARLY" in the caption, the log row says "left early · 39% of snaps", and the cooling-off line says which game. Two more things on that page looked wrong and were only unexplained: the line — an under takes the HIGHEST number any book posts (`odds.best_under_line`, the −233 pays for the cushion), so the page now says "Shopped number … the market’s centre is 64.5"; and the matchup card — "1st-most over 2 games" beside "+5%", because a 2-game rating is 14% this season and 86% last season's (`defensevs.SHRINK_GAMES` 12) at the measured pull, which the card's model line now says. **Every other prop and sport, same day** (Ethan: "make sure that Wilson 0 yard game issue doesn't affect any other players or picks or sports"): on the week-3 build 149 rows (72 players) carry a left-early game, every one flagged the same way. The matchup SENTENCE contradicted itself on 74 of 357 rows ("Tough matchup — MIN allow the 29th-fewest passing yards (289.5 a game)") because the rank is this season's games and the factor mostly last season's — where the two disagree it now says so (`defensevs.effect`). Basketball had a docstring promising early exits were excluded and nothing excluding them; measured on 2022-2025 WNBA and NBA box scores (`engine/exitfit.py`) a recent early exit stays (dropping it over-projects minutes by ~3) and older ones go when his last five are clean (.56 → .49 above, both leagues, every season) — `engine/nba/minutes.role_minutes`, named on the card. Baseball is measured on the box's own history first (`python3 exitfit.py mlb`); college publishes no snap counts, so every game stays in, the NFL's answer |
| §6 Every market the book sells, per position | ✅ | **2026-09-23, from the model scan.** `sources/nflverse.POSITION_MARKETS` built ONE market per position (WR yards, TE catches, RB rushing) while the odds pull bought all four for every player, so WR catches, TE yards and RB receiving lines were paid for and dropped. Each position now builds every market it holds — the first is its own, the rest carry `SECONDARY_FLOOR` (12 yards, 1.5 catches). Measured first on one walk-forward (2022-2025, top three by volume): ranking AUC WR catches 0.599, RB catches 0.605, RB rec yds 0.556, TE rec yds 0.544 against 0.556 / 0.575 / 0.565 for the three already carried; QB rushing 0.536 stays off. Roles are the volume rank on the team (`role_for`: wr1/wr2/wr3, rb1/rb2/rb3). Passing TDs got a matchup CARD and no multiplier: neither the defence's passing TDs nor its passing yards allowed predicted them held out (`defensevs.MODEL_STAT`). `python3 homecheck.py inputs` (`engine/inputcheck.py`) reads every league's live board and names any model step that moved nothing |
| §6a The volume markets the other AI bets | ✅ | **2026-09-27.** Ethan: "we dont have a market for interceptions, QB over or under rushing yards, or some other stuff that the ai recommends." Measured first (`marketfit.py`, walk-forward on the cached 2021-2025 box scores, held-out 2025): pass attempts 0.707, completions 0.696, carries 0.632, a quarterback's rushing yards 0.616 (level with a back's 0.616 in the same harness, which scores catches at 0.619) — all on: `player_pass_attempts`, `player_pass_completions`, `player_rush_attempts` on the request behind the drop-and-retry guard (+3 credits an event), `POSITION_MARKETS` builds them, Tier 1 with catches, `RANK_AUC` lets them reach Most Likely, the reads lean to them. Interceptions measured 0.540 (0.568 with the opponent's rate): a coin, so no key, no prop, no figure. **2026-10-05, round two** (Ethan: "QB interceptions … any other market we are missing"): `marketfit.py` now scores interceptions as a rate per attempt × projected attempts, × the opponent's takeaway rate, and off FTN's interception-worthy rate (`pass_int/att×att`, `+opp`, `+iw`, `+iw+own`), plus rush+rec yards, pass+rush yards, a kicker's points and field goals and a defender's tackles+assists — each measured on the box's nflverse cache before anything is bought; college measured the same arms on `cfbmarketfit.py` (0.611 ± 0.014 with the opponent, on the line). Wired only on a held-out figure clearing 0.60 with its ± under it. **2026-10-05, evening — interceptions BUILT (engine/passint):** his rate per attempt × the attempts this chain projects × the defence's interceptions forced (defensevs `qb_pass_int`), Poisson at 0.5, Tier 3. College measured the opponent as the model applies it at 0.529 → 0.638 held out 2023-25 and carries ×1.5 (`TRANSFER_CFB`); the NFL carries NO transfer and NO `RANK_AUC` figure until `python3 marketfit.py --opp` is run on the box's cache and pasted — until then the row prices, sits at Tier 3 on the edge board and stays off Most Likely. `player_pass_interceptions` is on the request behind the guard (17 credits an event). The defence's allowed attempts, completions and carries are rated and shown for the volume markets (not in the number: under a point of AUC on college). **The card lights the path to a pick** (engine/gamescan.interception_facts): his top targets by share, the corners over them with the passer rating each has allowed (tight coverage reads toward a pick, a soft side away from one), and his FTN interception-worthy rate against the league's — every one shown beside the number, none inside it until a held-out run says so. **The census** of every football market the API hangs against what we buy, build, price, rank and settle, with the per-market wiring of the one chain, is `docs/MARKET_CENSUS.md` (`python3 marketcensus.py --write`; a test holds the file to the tables) |
| §6b Step-ups across positions | 📏 measured, not applied | **2026-09-27.** Ethan: the other model "finds where other players are out and other players could step up" — "measure then apply". `python3 matefit.py --cross` (engine/matefit.cross_samples): one of a team's top two target-getters (18%+ of the targets) out, what the players at the OTHER positions do against their own form, games with nobody out at their own position only, 2022-2025 week 4+. Small and not significant: a TE's receiving yards with the WR leader out ×1.13 ± .13 (n 66), a WR's catches with the TE leader out ×1.12 ± .11 (n 27); in targets WRs +11% ± 9% (n 30, up all four seasons), the TE +7% ± 7% (n 68); a back's carries and targets do not move. Against +19% to +75% for the same-position step-ups (`teammates.EFFECT_SNAPS`), none clears `qbfit.shipped`'s rule, so nothing ships; `MIN_CROSS_N` (20) keeps a two-game cell from ever passing it |
| §7 A starting quarterback out | ✅ | **2026-09-23** (Ethan: "a lot of starting qbs out in the nfl right now … make sure the models notice that and we show that"). `engine/qbchange.py`: the starter (the team's leading QB by volume) is OUT when the injury report or the live board rules him out, or not starting when this week's depth chart names someone else; the replacement is the depth chart's QB1, else the team's second quarterback, whose props the slate now builds (`build_slate(qb_backups=True)`) and keeps only where he starts — the out starter's props go, and a team no longer carries two "starters" from the prior-season carry (`one_quarterback_each`). Measured (`python3 qbfit.py`, `engine/qbfit.py`, 2022-2025): behind a replacement under 90% of the starter's yards per attempt or with no real sample, receivers lost 10% of their yards (×0.897 ± .039) and 9% of their catches (×0.912 ± .031), every season; behind a similar replacement nothing cleared two standard errors and three seasons of four, and nothing else moves — tight ends, backs and touchdowns are shown the change and left alone. Every row of that team carries `qb_card` (under the pick, the Most Likely card, the touchdown rows, a Quarterback section on the pick page), every game card says it (the close prices a QB change fully — `engine/nflinfo` — our own rating does not), the board carries `qb_changes`, and Ask reads it (`starting_qb_out`) |
| §7 A teammate out at his position | ✅ | **2026-09-23** (Ethan: "make sure everything we pull, all the data we use is actually being projected to the pick … Most Likely is number one … we also need our model to adjust accordingly"). The ripple below was SHOWN and moved nothing because `ripplefit` asks the edge board's question (does it beat the close). The Most Likely board asks whether it predicts what the player does, and it does, more than anything else this model reads. `engine/matefit.py` (`python3 matefit.py`, 2022-2025): for every top-three WR, TE and RB by per-game volume from week 4, actual over the projection's own form base, split by whether a teammate ranked ABOVE or BELOW him was out and whether that teammate played the team's previous week ("new") or was already out ("cont"), against games with all three playing; shipped where two standard errors from 1.0 and three seasons of four (`qbfit.shipped`). Shipped (`engine/teammates.EFFECT`): RB rushing ×1.647 new / ×1.337 continuing / ×1.102 with the man behind him just out; RB catches ×1.636 / ×1.126; TE catches ×1.452 / ×1.201; WR catches ×1.180 / ×1.091; WR yards ×1.107 continuing. **The same answer on every Python since 2026-11-04**: Python 3.12 changed how floats are added, and a form blend landing exactly on a market's floor (Latavius Murray's 8, 22 and 15 rushing yards) fell an ulp under it on 3.12+ and its game was dropped, so the fit gave ×1.103 where ×1.102 shipped and could not be reproduced on the box; the sums are exact now (`math.fsum` in `statmath` and `qbfit.measure`) and a blend on the floor counts (`matefit.below_floor`). The table above was right as shipped; the snap-ranked one (`teammates.EFFECT_SNAPS`), stale since the snap file's HB became a back on 10-12, was refitted (none moved more than .006). **Refitted again 2026-12-09**, both tables, on the 2022-2025 box scores and snap counts as fetched 2026-12-08 (a few games joined; each cell's count up 1 to 4): fourteen cells moved, none by more than .008 (a back's rushing yards behind a starter just ruled out, on snaps, ×1.657 → ×1.665), each well inside its standard error; the same cells ship. The card's percent is now read off the ×x.xx printed beside it (`teammates._pct`), so ×1.645 says 65% beside ×1.65, never 64. Everything else — every touchdown, TE and back yards, the rest — printed and not applied, and the card says "Shown for you". `nfl_build` stamps each game with the same depth order the fit used (`teammates.depth_table`) and who the report or live board rules out (OUT, IR, Doubtful); a continuing absence is not added for a player the reset rule already re-projected from his games since the change. It moves the number in its own chain step, "Who plays around him" (`lineup`), together with the QB change — both measured, so neither sits under the hand-tuned cap (×0.85–1.18) that could clip them. Every row carries `mate_card` (under the pick, the Most Likely card, the touchdown rows, a Teammate out section on the pick page), and Ask reads it (`teammate_out`). **Replacement quarterbacks** were projected from every appearance, relief outings of three throws included — a third under what they threw starting (bias ×0.64 → ×1.03, RMSE 110 → 83 on 2022-2025 replacement starts); passing yards and passing TDs now read only games with 15+ attempts (`nflverse.QB_START_ATTEMPTS`), the season's logs and the carried prior season both. **A wiring check** (`inputcheck.wiring`, in `homecheck.py inputs`) proves on each build that base × steps is the projection, the lineup step is the cards' applied product, and each Most Likely row's projection and probability come from its prop row (local 2025 week 10 rebuild: 587 rows, none off) |
| §7 Injury ripple | 🟡 | **Two injury sources since 2026-09-07.** The weekly nflverse report (the club's filed designation, re-downloaded twice a day) never lists a man on injured reserve and cannot list a Saturday move; ESPN's live board (`engine/sources/espninjuries.py`, cache-served inside ten minutes) is now folded into the slate by `injuries.live_injuries` + `merge_injuries` (the more severe designation wins; Questionable/Doubtful age out after seven days, OUT/IR stand), so the own-player hold and the knock-on multipliers read both — and the weekly report's 404 before a season's first week no longer empties the slate when the live board is in hand. `injury_status` in recommendations.json says what each source carried (`weekly`, `live`, `live_added`). **Teammate redistribution is not priced on the EDGE board's terms** (since 2026-09-23 the projection moves for it — the row above — because it predicts what the player does; whether it beats the close is still this row's open question): the share model below does not lift the next back's number — `engine/redistribute.py` measures it and THE_INFORMATION_TEST (the model's disagreement with the price ranks winners at 0.479) is why no new input enters the grade until one beats the close. `engine/injuries.py` holds clouded players + boosts beneficiaries; the QB-dependency watch (`engine/sources/depthcharts.py` `qb_dependency`) stamps a warning on every pass-catcher prop when the QB1 changed week-over-week or carries a concern status — rides the automated refresh via `--depth`. **The redistribution is now MEASURED** — `engine/redistribute.py`, `launch.py --ripple <TEAM> "<Player>" [targets|carries]`. What `injuries.py` did until 2026-09-23 was a table of INVENTED multipliers (1.09 for an opposing CB1, 1.06 for a DT, 0.95 for own LT) — plausible, round, and identical for every team and player. **They are measured now** (`python3 injuryfit.py`, `engine/injuryfit.py`, 2022-2024 through the build's own injury and depth-chart parsers): a starting corner out moves a receiver's yards ×1.03 and catches ×1.06, a tight end ×1.03; an interior lineman out moves a back's rushing ×1.02; the own-tackle rule holds for receivers (×0.96) and was DROPPED for quarterbacks (measured ×1.00). Each rule fires once however many are out (`injuries.KNOCK_ONS`). The slot-corner rule stays hand-set at ×1.08 — it could never fire before (every receiver was "wr1") and three seasons hold 33 of its games. This compares the same teammates' usage SHARE in the weeks a player played against the weeks he did not, so game script cancels: a teammate's raw targets rise when the team throws 45 times and fall when it throws 22. Absence is read from the stats rather than an injury report — a report says who was listed, the stats say who did not play. `MIN_OUT_GAMES`=3 is the floor, and below it the report prints the shape and says outright it is not evidence. **Replacing the invented multipliers with measured shares is the PRICING change and waits** (THE_INFORMATION_TEST). **Since 2026-09-14 the measurement is ON THE CARD and the pricing question is ON THE LAB PAGE.** `redistribute.ripples_for_props` (called by `nfl_build.py` before the slate is priced, threaded through `pipeline.price_props` onto every row, so the Most Likely rows carry it) puts "Pacheco out — over his 4 missed games, Hunt absorbed +11% of the carries" on the beneficiary's card where the sample clears the floor and "usage likely up; not enough games to measure" where it does not — the season is in the week key and the window starts the week the absent man first appeared, per season, so a signing or a rookie is not "missed" before he arrived. The share itself does not move the projection; the measured teammate-out multiplier (row above) does. `engine/ripplefit.py` is the information test for the other half: on every beneficiary-week with a stored close where a same-group teammate had no stats row, actual − close with its standard error, the predicted extra production (share delta × team volume × his rate, from strictly earlier weeks) regressed on it, fitted on the earlier season(s) and judged on the latest, and a bet rule at the stored over price. A market CLEARS when the judged season's residual sits two standard errors above zero AND the bet rule pays; the verdict is stored (`ripplefit.json` in the models directory) and shown on the Lab page's NFL section every week (`lab.ripple_section`). There is deliberately no pricing hook until a market clears — `tests/test_ripplefit.py` pins that the projection, the evaluator, the pipeline and the build do not read the verdict |
| §7 Fatigue model | ✅ | `engine/fatigue.py` — the schedule data really was already there and nothing read it. nflverse ships `home_rest`/`away_rest` precomputed (byes, holiday games and the opener handled), the Eastern kickoff on every row, and a neutral-site flag that in the NFL means an international trip. Three circumstances come out: the **short week** (4 days) against its mirror **off a bye** (13+), the **rest mismatch** between the two sides, and the **body clock** — kickoffs are ET, so a Pacific team in the 13:00 window starts at 10:00 by its own clock and a London game is earlier still. Ships as EVIDENCE, not a modifier: reasons and warnings on the card plus `rest_days`/`body_clock` journaled, so the blind-spot miner bands and slices them under the same false-discovery control as every other dimension and the gate vetoes a convicted pocket. The published effect sizes are small and contested — exactly where a hand-tuned multiplier becomes a permanent guess — so the multiplier waits for our own measurement |
| §7 Wind bands | ✅ | **A retractable roof nobody has called reads as closed, 2026-11-12** (`engine/nflwx.retractable_unset`): nflverse writes a game's roof only once it is played, so every coming game at the five retractable roofs arrived blank and took the forecast as open air (49ers at Cowboys: a 15 mph wind and 56% rain, passing yards −12%). 2016-2025, 362 of those clubs' 412 home games were played closed and the 48 open ones were fair days (5 mph on average, none in rain), so a blank roof there is read as closed and the card says so; a roof the schedule calls is taken as written. **Completions and a kicker's points, 2026-11-12** (Ethan: "I feel like we are not putting weather as a factor for the picks"): both priced since October and never measured, so rain and wind left them alone. Measured the same way (`engine/wxfit.MARKETS`, ten seasons, the same rule): a quarterback's completions ×0.917 in rain, ×0.949 at 12-18 mph and ×0.935 at 18+; a kicker's points (three a field goal, one an extra point) ×0.930 from 12 mph, 18+ carried from 12-18. Their forecast rows come from what each forecast range turned into (`wxfit.FORECAST_SHARES`, which give every row the droplet measured back to within 0.001; `wxfit.forecast_row`). Pass attempts (×0.98 ± .01 at 12-18), field goals made (×0.96 ± .04) and a kicker in rain (×0.94 ± .05) or cold (×0.90 ± .05) measured nothing clear and stay untouched. A pick's weather bullet is now signed by its own market's factor for that condition (`weather.WeatherEffect.by_kind`, `sign_for`): a back's carries OVER in rain is with the rain, and a market the weather leaves alone says so. **Rain and a back's carries, 2026-11-06** (Ethan, Ravens-Jaguars in the rain: "it pushes more towards his over"; `docs/WEATHER_AND_QB_2026-11-06.md`): teams run more in rain — the backs' carries ×1.069, 140 team-games, nine seasons of ten, measured on the team (`engine/wxfit.TEAM_MARKETS`) because a back keeps his share — so a back's carries take the step at the forecast's chance; his rushing yards are left alone (per carry they fell in rain in eight seasons of eleven). Rain games went ~2.2 points a team under the closing total (sky at kickoff, ten seasons of eleven); `python3 wxfit.py --totals` asks whether the forecast knew, before the totals take any weather. **Measured 2026-09-23** (Ethan: "if it was a wind game it would should make passing props lower … it doesn't seem like the model is tracking the weather"). Two things were wrong. The forecast never reached a projection: `nfl_build.show_games` stamped Open-Meteo's kickoff hour (`engine/nflwx.py`) on its own list of games and `build_slate` read the schedule again, so every outdoor game the projections and the published cards saw was the 60°F / 6 mph prior — `build_slate(games=…)` now takes the stamped list. And the bands were the spec's, hand-set. `engine/wxfit.py` (`python3 wxfit.py`, 2016-2025, every player-game from week 4 against the projection's own form base; each condition measured where the others are absent; the kickoff sky from nflverse's play-by-play game book text) — applied where two standard errors from 1.0, more than half the seasons agree and 40+ games stand behind it, a stronger wind band that cannot clear alone taking the band below it: **wind** — passing yards ×0.926 at 12-18 mph / ×0.92 at 18+, passing TDs ×0.841, receivers' yards ×0.955 from 8 mph / ×0.92 / ×0.904 and catches ×0.953 from 12; backs untouched (the spec's rushing LIFT measured ×1.00-1.05, nothing clear). **Rain**, the biggest weather effect: receivers ×0.869 yards / ×0.897 catches, quarterbacks ×0.887 yards / ×0.836 TDs, backs' receiving ×0.791 / ×0.841 — applied at the forecast's own chance (a 70% chance is 70% of the effect), nothing below 30%. **Snow**: receivers ×0.834 / ×0.805 (a quarterback's 22 snow starts are too few). **Cold alone**: nothing clear once wind, rain and snow are separated — the ≤20°F haircut is gone. **Touchdowns** per point of the book's implied total (the anytime rate starts from it): a receiver's or tight end's ×0.865 at 12+ mph and ×0.811 in rain; a back's or a quarterback's own (rushing) untouched — the spec's 20 mph cut had applied to quarterbacks too. Weather now sits outside the hand-tuned ×0.85-1.18 cap, as the lineup step does: it was clipping an 18 mph cut on a receiver facing a good pass defence. College reads the same table (its forecast games are too few to measure alone) and now sees the chance of rain it was dropping. ≥25 mph still blocks deep-passing markets in `rules.py`. Droplet: `python3 homecheck.py weather` (did the forecast land) and `python3 wxfit.py --scale` (does Open-Meteo's forecast read wind on the game book's scale, 2023-2025). **It does, where it matters — measured twice the same night** (Ethan's droplet): over 492 outdoor games the median forecast/reported RATIO was 0.714, and for an hour the board divided every forecast by it; the by-range table the check then printed showed a calm-day artifact (a game book writes "6 mph" when the forecast said 2) — forecast 7-10 → reported 9, 10-13 → 10, 13+ → 14 — and the converted forecast landing in the reported wind's band 49% of the time against 57% as read. The third run asked the question that matters — at each forecast range, the measured cut averaged over the reported winds those forecasts became, against the cut the board gave: the board under-cut light forecasts (receivers' yards at 7-10 mph: measured −3.8%, board −2.6%) and over-cut 13+ ones (passing TDs −10% measured, −16% given), and the best single scale (×1.18) only traded one miss for the other. So a forecast now takes its range's measured cut (`weather.WIND_FORECAST`, `TD_WIND_FORECAST`: receivers' yards −1.5% / −2.2% / −3.8% / −5.1% / −6.7% across 0-4 / 4-7 / 7-10 / 10-13 / 13+ mph), a played game's reported wind keeps the band table, and the game card's weather mark lights only at a 3%+ cut (`pipeline.MATERIAL_WEATHER`) so an ordinary open-air day does not. `wxfit.py --scale` prints the measured table against the board's and says "nothing to change" or the new rows. A neutral site finds its own weather from the schedule's stadium name (`nflwx.venue_coords`: Rio, London, Munich, Frankfurt, Berlin, São Paulo, Mexico City, Madrid, Dublin, Paris, Melbourne) instead of keeping the prior |
| §7 Referee crews | 📋 | **Half wrong, measured 2026-08-09.** nflverse's `officials/officials.csv` exists and answers 200 — 21,901 rows, 2015 through 2025 week 23, 285 referee assignments across 17 referees in 2025 — so a per-referee TENDENCY is computable from history joined to our own `games` table. What is not available is the forward ASSIGNMENT: that file carries games already played, and the NFL announces the coming week's crews through press channels rather than any feed we can read. Without a pre-game assignment a referee tendency cannot reach a price, which is why this stays parked rather than becoming a task |
| §8 Market tiers | ✅ | `engine/quality.py` `MARKET_TIER` — T1 receptions · T2 yardage · T3 anytime TD (quarantined on its own board) |
| §8 Volatility rating | ✅ | `engine/quality.py` `VOLATILITY` — LOW/MEDIUM/HIGH/EXTREME on every play, shown on the card |
| §9 Correlation engine | ✅ | `engine/correlation.py` — flags positive/negative pairs, rejects incoherent pairings, counts correlated bets as combined exposure |
| §10 Unified 0–100 grade | ✅ | `engine/quality.py` `quality_score` with the spec's exact weights (40/15/15/10/10/10); letter = A+/A/B+/Pass; **no Leans** — the Lean tier was deleted from the prop grader. **One score for EVERY board since 2026-09-02** (Ethan, closing the NFL readiness audit: "1. 0-100"): game lines (`quality.game_bet_score`, edge over neutral context — tops out at 75/B+, the minimum stake, because a side or total measures none of the other five components) and the long-shot boards (`quality.longshot_score`, edge + the role's expected chances as the stability component) now grade on the same letters. Before that, game lines graded Strong Play/Play/Pass through `betting._grade` and the long-shot boards Strong Play/Play/Lean/Pass through `longshots._grade` — three ladders, one of which published Leans at 1.5% of edge. Consequence, stated: a Tier 3 pick (anytime TD, home run) grades only when a book's price is clearly longer than the consensus, because §3's 6% bar sits above the 5% a credible consensus disagreement can reach after the market shrink — §8's "only at clearly outlier prices", now enforced; the watchlists (most-likely scorers, HR watch) carry the rest, ungraded and unjournaled |
| §10 Fractional Kelly | 🟡 | `betting._kelly_stake` — Kelly VETOES (a non-positive fraction is no bet at any size) and the PRICE sizes: `engine/staking.py`'s ladder replaced Kelly-times-grade on 2026-08-12, measured, because sizing on conviction put the most money on the worst bets (flat 1u −12.96% vs as-staked −20.96% vs what the sizing rules asked −25.49%, 113 settled). The quarter/half fraction still selects, and no longer sets a size |
| §10 Bankroll caps | 🟡 | 5u/game & 15u/slate with correlated bets counted together (`engine/correlation.py` `apply_exposure_caps`) — live. The per-play grade cap (2u/1u/0.5u, `engine.quality.STAKE_CAP_U`) is NOT: the ladder retired it, its price ends (0.35u–1.25u) bound a single play instead, and re-measuring it on 1,050 settled NFL game bets (2026-09-02) found it halves the money staked and leaves ROI inside the noise band — see the table in `engine/staking.py` |
| §10 Drawdown rule | ✅ | `engine/ledger.py` `drawdown_factor` — 10u peak-to-trough halves every stake until recovery; applied at build time |
| §11 CLV logging | ✅ | `engine/ledger.py`: line/price at bet, close capture, CLV, process grade, devigged prob, model prob, EV, market — per bet |
| §11 Why won/lost | ✅ | Process column separates "good bet lost" from "bad bet won" via CLV; `engine/causes.py` tags every settled loss with its measured circumstance — blowout (final margin off the ingested scores, via the player's own result row), short run (journaled projected vs actual minutes, hoops), or variance — inside the settle pass, journaled on the row, chipped on The Book's receipts, and handed to the nightly postmortem so the prose narrates tags instead of guessing causes |
| §11 Review cycle | ✅ | `edge_audit.py` + `backtest.py` + the Record page's bucket tables — the measured-evidence loop that already re-fit this model once. **Published as of The Lab** (`engine/lab.py` → `web/data/backtest.json` → the Lab page): every walk-forward harness this machine's data supports is replayed weekly from the maintenance pass and rendered — skill vs the base-rate baseline, reliability bins, sharpness, and ROI split by pricing basis. The page refuses to headline an ROI under 100 bets or one priced against naive baseline lines, and names what each sport still lacks rather than omitting it |
| §12 Historical similarity | ✅ | `engine/comps.py` — the OUTSIDE view. Walks the ingested logs, reconstructs each past game's trailing form as it stood before that game was played, and reports the empirical rate at which players in tonight's form band cleared tonight's number. No distribution is assumed; the record is counted. Wired into all five prop boards (NFL, MLB, CFB, NBA, WNBA) as evidence + a divergence warning — never a price input until measured. Past-only by construction (a spot never sees its own result), per-sport and per-market isolated, `MIN_COMPS`=50 |
| §13 Live betting | 📋 by design | `rules.block_live_games` — pre-game model refuses in-play prices; a live model is a separate future build, per the discipline clause |
| §14 Output format | ✅ | Card shows bet/book/price, fair vs model prob, post-haircut edge, 0–100 grade + tier, volatility, Kelly stake, risks (warnings), correlations; slate carries the freshness stamp |

**Parked list, in priority order for future sessions:** EPA/PROE aggregation
from the already-ingested nflverse pbp → richer volume projections; the
role-reset rule; injury redistribution; alt-line ladders if the odds plan
allows; historical similarity comps; referee/alignment/coordinator feeds if a
free source appears.


---

# Appendix — the stopping rule, written 2026-08-07

Before Week 1, and deliberately so. A stopping rule chosen after seeing a
season is not a stopping rule.

## Why NFL is exposed to exactly what happened to MLB

`MARKET_TIER` in `engine/quality.py` is entirely NFL markets — receptions
tier 1, pass/rush/rec yards tier 2 — and `TIER_MIN_EDGE` and `TIER_SHRINK`
are shared with every other sport. So NFL prices through the same gate,
with the same window:

| market | tier | window |
|---|---|---|
| receptions | 1 | 2.5% – 5.0% |
| pass_yds, rush_yds, rec_yds | 2 | 3.0% – 4.5% |

`barcheck.py` showed what a 12-point over-claim does to a window that
narrow: the honest floor lands around three times the ceiling, and no edge
can satisfy both ends. **If NFL over-claims the way MLB does, there is no
honest NFL board either.**

MLB took **247 settled bets** to make that visible, and it stayed
invisible the whole way because the deep fitter — 282,862 samples — kept
reporting the model as fine. It is blind to selection by construction, and
so was everything downstream.

## The rule

`nflguard.py`. Sequential, because NFL will not produce 247 bets until
December and finding out in December is the same as not finding out.

* Look after each date, never before **25** settled bets.
* Statistic: the cumulative calibration z, `(Σp − wins) / √Σp(1−p)`.
* Fire at **z 2.5**. First crossing wins.

**z 2.5 is not a single-look significance level.** Looking weekly and
firing at 2.0 false-alarms on roughly one honest season in ten. The
boundary was picked by simulating honest seasons:

| boundary | 8/week | 15/week | 25/week |
|---|---|---|---|
| z 2.00 | 8.9% | 9.5% | 11.8% |
| **z 2.50** | **3.2%** | **3.0%** | **4.3%** |
| z 3.00 | 0.7% | 1.1% | 1.5% |

## What it catches, and what it does not

Simulated over 1,200 seasons per cell:

| true gap | volume | caught | median at |
|---|---|---|---|
| 12 points | 15/week | 96% | 105 bets (week 7) |
| 8 points | 15/week | 64% | 135 bets (week 9) |
| 5 points | 15/week | 30% | 150 bets (week 10) |

Read the bottom row before trusting a quiet season. **A 5-point over-claim
usually runs all year undetected — and 5 points already inverts the edge
window** (it needs a 7.5% floor against a 5.0% ceiling). Silence means not
catastrophically dishonest. It does not mean honest.

## What firing does

It reports. It does not disable the board, and it must not — that is a
pricing change and belongs to a person. What it buys is finding out in
week 7 instead of after the season, which is the entire difference between
this and what happened to MLB.

`watch.py` runs it nightly for both NFL and CFB, so the crossing arrives
as a notification rather than as something remembered.

---

# Appendix — the prior-season carry, written 2026-08-07

## The hole

`player_game_logs` keeps only `0 < wk < upto_week` — one season, no
cross-season carry anywhere in the file — and `build_slate` skips any
player with fewer than three logs. Week 1 has zero prior weeks, week 2 has
one, week 3 has two. Measured against the cached 2025 season:

| week | props | players |
|---|---|---|
| 1 | 0 | 0 |
| 2 | 0 | 0 |
| 3 | 0 | 0 |
| 4 | 235 | 235 |
| 5 | 231 | 231 |

**The NFL prop board switched itself off for the first three weeks of every
season.** For 2026 that is Sep 9 to Oct 1. The game-level board was never
affected — `build_games` needs only the schedule, and the cached nflverse
schedule already carries real spreads and totals for all 16 week-1 games.

The feed that makes the repair possible is the season roster
(`roster_{season}.csv`), which — unlike weekly stats — exists before a snap
is played. 2,930 rows for 2026, 915 of them at QB/RB/WR/TE. The carry
supplies the numbers; the roster supplies the team those numbers now belong
to, which is the only place a player who changed clubs is on the new one.

## What was fitted, and what it corrected

2024 → 2025 weeks 1-3, REG only, players with ≥8 prior games. Sweeping `k`
in `w = n/(n+k)`, scoring MAE against what the player actually did:

| market | best k | MAE k=0 | MAE k=2 | MAE k=∞ |
|---|---|---|---|---|
| pass_yds | 2 | 50.53 | 50.18 | 54.46 |
| rush_yds | 0 | 16.64 | 16.64 | 26.82 |
| rec_yds | 2 | 14.96 | 14.88 | 20.76 |
| receptions | 2 | 1.10 | 1.09 | 1.64 |

**This corrected the design.** The plan assumed a stale season needed heavy
regression toward the positional mean. Measured, that is wrong in the
expensive direction: shrinking all the way costs 39% on receiving yards.
A carried season is good evidence and should be used near face value. The
fitted `k = 2` pulls a 17-game log 11% toward the anchor, and the gain over
no shrink at all is under 1% — its real work is at low `n`, where
`n/(n+2)` bites harder on its own.

The anchor is the mean of qualified players' **season means**, not the mean
of every player-game row. Those differ: on 2025 the row-mean drags the QB
anchor to 184.1 against 196.7 for the players who actually held a job,
because 38 of the 81 quarterbacks in the feed never cleared the floor. The
constant was fitted against the second construction, so shipping the first
would have left it calibrated for an anchor the code no longer computed.

## Why the offseason reset warns instead of discarding

§5's reset rule is right that a trade resets the sample, and
`engine/reset.py` applies it mid-season, where discarding still leaves you
the games since. **The offseason case is a different shape**: there is
nothing since, so "discard" means the player leaves the board — the exact
failure the carry exists to fix. That cost needs evidence, and the evidence
does not support paying it:

* Raw MAE said movers beat stayers for receivers (12.00 vs 14.96). That is
  the level confound — movers averaged 30.1 yards against 36.8, and MAE is
  not scale-free.
* Level-matched on relative error inside baseline-median halves, the
  comparison contradicts itself: rec_yds −46% / −0%, receptions −6% / +20%,
  rush_yds −12% / +11%, pass_yds +88% / −43%. Every cell suggesting movers
  are worse (n=6, n=6, n=18) is contradicted by one of similar or greater
  size going the other way.
* Fitting the shrink separately for movers returns the **same k = 2**. If a
  changed team really made last season stale, movers would want more shrink
  than stayers. They do not.

So a detected reset is reported on the card and the sample is kept.
`DISCARD_ON_RESET` exists so that decision can be revisited rather than
rediscovered; flipping it is justified at roughly 60+ movers in a single
market, which is three or four seasons of accumulation.

**But a mover is not staked.** `STAKE_ON_RESET` is False, so he stays on
the board and cannot become a recommended bet while last season is the
only sample there is. That is not a claim the fit refutes — it is the
recognition that "keep him on the board" and "put money on him" are
different questions with different burdens. At n = 9 to 42 per market a
20% degradation would be invisible, so the measurement licenses the first
(no evidence he is bad) and not the second (no evidence he is fine).

The asymmetry decides it: a bet not taken costs nothing; a bet taken on a
baseline describing a job the player no longer holds costs money. Weeks
1-3 are also the stretch where the model is least checkable — `nflguard`
needs 25 settled bets before it reports anything — so caution is at its
cheapest exactly there. The card says the pick was held back and why.

Detectable across an offseason: **team change** (roster against the prior
season's last team, clean and complete) and **head-coach change** (the
schedule carries a coach on every row of both seasons — the same
under-detecting proxy for "coordinator change" that `reset.py` documents).
**Role change is not detectable**: it needs snap share, and a season with
no games has no snaps. Under-detection, never false detection.

## The two traps this opened, both closed

**A carried week number belongs to last season.** `reset.apply_to_slate`
keeps `g.week >= reset_week`, so without a guard a carried week 17 would
sail past a week-14 reset and become "post-reset" evidence about a job that
ended a year before the reset happened. Carried games are now excluded from
that window outright.

**`compute_form` reads the log list positionally** — `last1`, `last3`,
`last5` are slices, not week lookups. Current-season games are therefore
concatenated *ahead* of carried ones rather than sorted in with them;
sorting by week would put last September's finale in front of this week's
opener.

## Running it

    python3 nfl_build.py 2026 1 --carry --injuries --depth

`launch.py` passes `--carry` on every NFL refresh. It stands itself down as
soon as the season has three real games, so there is nothing to switch off
in October. Every carried recommendation says so on its card, and a
detected offseason reset says that too.

On the 2026 week-1 slate it builds **293 props across all 32 teams**, 105
of them flagged as offseason movers. Note that without `--odds` every edge
reads +0.0%: the proxy line is derived from our own baseline, so the model
is pricing against itself. Real edges need real book lines.

## Target share, air-yards share and WOPR are scanned against the close (2026-09-07)

Ethan, 2026-09-07, on the data a winning model needs: "NFL routes, target
share and air yards from Next Gen Stats and play-by-play, where the model
uses snap counts and weekly totals today."

Targets and air yards were already stored per player per week
(`ingest.NFL_USAGE_MARKETS`) and already scanned by `formbook.signal_scan`
as raw counts. A count is half a signal: eight targets on a team that
threw twenty is a featured role and eight on a team that threw forty is
not, and the book prices the role. The scan now also scores, on the two
receiving markets, the player's SHARE of his team's week — `target_share`,
`air_share` — and `wopr` (1.5 × target share + 0.7 × air-yards share).
Team totals come from the rows' own `team` column, so no name join is
involved; a week with no denominator on file is None, never zero.

Signals only. Nothing here reaches a price. The rule from the plan is
that an input earns a place through the information test first; the AUC
these post on the droplet's harvested closes is that test. Routes are not
here because no free feed carries them.

```bash
cd /srv/qellys && sudo -u qellys python3 -c "
from engine import db, formbook
c = db.connect()
for m in ('rec_yds', 'receptions'):
    out = formbook.signal_scan(c, m)
    print(m, {k: v for k, v in out.get('signals', {}).items() if k in ('targets','target_share','air_share','wopr')},
          'thin:', {k: v for k, v in out.get('thin', {}).items() if k in ('target_share','air_share','wopr')})"
```

A share reading `z` beyond 2 on the held-out weeks while the raw count
does not is the finding that would justify pricing the role; a share in
`thin` means fewer than 400 book-priced pairs carry a denominator yet.
