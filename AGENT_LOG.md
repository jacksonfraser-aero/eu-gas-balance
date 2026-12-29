# Agent Log

How AI agents were used on eu-gas-balance, and what went wrong. Agents work from written briefs in their own git worktrees and branch, they are told not to edit existing tests and never commit. I personally review, commit and merge everything. A read-only reviewer subagent (Read, Grep, Glob) checks each pull request for lookahead bias, unit errors, double counting and train/test leakage.

## T3: EIA weekly US storage loader (PR #1, 23 Dec 2026)

**AGENT:** eia-loader, worktree 'egb-eia', branch 'agent/eia-loader', brief 'brief/T3-eia-loader.md'.

**What it did:** loader for EIA weekly working gas, lower 48 and five regions, 2010 onward, with validation and offline tests. Found the series through API, left out the South Central salt and non-salt subsets to avoid counting them twice, and sourced the heat content (1037 Btu/cf, EIA Monthly Energy Review) with a cross-check from production in Btu over production in Bcf.

**What went wrong:** 

| Problem | Caught by | Decision |
|---|---|---|
| I created the worktree before committing the brief, so the agent's branch had an empty brief. | The agent | Fast-forwarded the branch to main. Commit the brief before creating the worktree. |
| The brief said `test/` in one place and `tests/` in another. | The agent | It used `tests/` and flagged it. Correct. |
| Paging sorted only by week, so at the 5,000-row page boundary one row came back twice and another was lost, with the row count unchanged. | The agent's own duplicate check, which stopped the write | Fixed with a second sort key. No bad data was written. |
| The brief's 1 Bcf regions-vs-total tolerance was tighter than EIA's rounding allows (885 weeks: 558 exact, 317 off by 1, 10 off by 2). The agent recommended 2 Bcf, the largest gap observed. | Validation on real data | I set 3 Bcf, the most that rounding six whole-Bcf figures can produce, so the tolerance is derived rather than fitted to the sample (`9ae1800`). |
| API key could appear in error messages, since it is sent in the URL: 4xx errors and connection errors both print the URL. | Reviewer (it found the 4xx case; I added connection errors) | Errors re-raised with status code and offset only, unchained. Test with a mocked 403. |
| Validation could not see weeks missing from the start or end of the download. | Reviewer | Raises if the first week is late or the latest week is stale. |
| Tests would not catch swapped region labels, or a tolerance anywhere between 1 and 4 Bcf. | Reviewer | Pinned all six regions for 11 Dec; tests at 3 Bcf (passes) and 4 Bcf (raises). |
| The agent set the staleness limit at 13 days, the normal maximum age, so a one-day holiday delay would stop the pipeline. | My review | 16 days: 13 plus 3 days of holiday delay. |
| The reviewer called the 3 Bcf tolerance a blocker. | My review | Rejected: a deliberate, documented change. It saw the files but not the pull request description. Next time it gets the description too. |
| The reviewer first said it had checked 127 weeks by hand, then retracted it; it also gave a 2010 heat content from memory. | Its own correction; my review | Only findings with file and line evidence were accepted. The memory figure was not used. |
| My mistake: `git stash` took the agent's fixes as well as my change, so both went into one commit labelled as mine. | GitHub showed 3 commits instead of 4 | Reworded the commit to say what it contains (`3783598`). |
| My mistake: merged with a failing test. My staleness test edit used the wrong values, and I did not rerun the suite on the final commit. | pytest on main after merging | Fixed in `0074d4c`. Added a GitHub Actions workflow running the tests on every push and pull request (`f46b4be`). |

**Deferred to the US model (T5):** EIA publishes weekly the following Thursday, so a backtest may only use weeks released by its as-of date. Fit in Bcf, since one heat content is applied to all years. The total and the regions share a column, so always a filter on region. Net witdrawal is empy for the first week.

## T2 and T3b in parallel: region refactor (PR #3) and US LNG exports (PR #2), 23 Dec 2026

**Set-up:** two agents at once, each in its own worktree and branch, with no files in common. Briefs committed before the worktrees were created, and checked to be in both. Each agent planned first; I read both plans before approving either. The reviewer was given each pull request's description, and required to show evidence for anything it called clean.

**T2 (refactor agent):** moved Europe-specific settings into `src/regions.py`, with region as a keyword-only argument defaulting to Europe, so every name the Europe regression test uses still works. It compared every output before and after, not just the one file the brief named, and ran a made-up second region through all four scripts.

**T3b (lng-exports agent):** loader for EIA series N9133US2 (monthly LNG exports, MMcf), with row count, unit and series checks beyond the brief. It found that the pre-2016 series is largely re-exports.

| Problem | Caught by | Decision |
|---|---|---|
| T2's equivalence check used the test fixture's LNG data, because the ALSI files weren't in its worktree. | The agent, in its summary | I ran the four model scripts on real data in main and in the branch: identical apart from folder names in two log lines. |
| T3b's plan offered to duplicate 20 lines of request code, or have me change `fetch_eia.py` mid-task. | The agent | Duplicated, so the branch didn't depend on a change made to main after it was created. Merging the two is a follow-up. |
| The reviewer found a lookahead I hadn't noticed: weather weights use today's storage capacities across all of history (`fetch_weather.py:59`). | Reviewer, unprompted | Fixed. Weights now use each date's capacities (2015 capacities before AGSI starts, which were known before every test winter). Fair MAE moved from 64.7 to 65.4 TWh over seven winters, and from 53.8 to 52.0 on the four with a full five-year history. |
| The reviewer found a second lookahead nobody had spotted: LNG gaps are interpolated towards the next value, after the gap. | Reviewer | Fixed. Gaps now carry the last known value forward for up to a week. No days were actually missing, so no numbers changed. |
| My pull request said US LNG exports measure feedgas, and that pre-2016 exports were mostly re-exports. Exports understate feedgas, and Alaskan cargoes were also exported. | Reviewer | Corrected the description. The T5 model starts the LNG effect in 2016. |
| An unnamed MMcf to Bcf factor. | Reviewer | Named it. |
| My mistake: committed that edit before defining the constant, and without running pytest. | GitHub Actions failed on the pull request (`cfd42f3`) | Fixed in `b982659` before merging. Unlike PR #1, CI caught it before main. |

**Reviewer, compared with PR #1:** every finding had a file and line, unchecked claims were labelled as such, and documented decisions were not treated as blockers. It still gave two figures from memory, but marked them as unchecked.

**For T4:** `fetch_weather.py` should read its settings, including `capacity_dir`, from `regions.py`. Turn `holidays` into an explicit start and end (US holidays would break the current form). Split `month_effects` into the month dummies and the trend months.

## T4: US Weather (PR #4, 24-25 Dec 2026)

23 cities in EIA's five storage regions, , weighted by 2009 residential and commercial gas use (from before the storage data), HDD and CDD at 65°F, each city in its local time. fetch_weather.py now reads Europe's settings from regions.py.

| Problem | Caught by | Decision |
|---|---|---|
| Ohio is in EIA's East region, not the Midwest; guessing regions from memory would have misplaced it. | Checking EIA's definitions before writing code | Regions taken from EIA's published list. |
| Regional storage before June 2015 is EIA's estimate, not reported data. | Same check | The US model uses the Lower 48 total. |
| A record warm autumn (October and November HDD 27% below the 1991-2020 average, lower than any year since 1991) looked like a bug. | My own check | Verified month by month and against the AGA's gas-weighted HDD (35% vs 33% below normal in October) and EIA's draws. Real. |
| Two tests did not test what their names claimed: the HDD test never ran the US code, and nothing tied the 23 hand-copied weights to EIA's data. | Reviewer | Calculation moved into a function the test calls; 2009 EIA data saved as a fixture and all 23 values tested against it. |
| My PR description said the weights came from before the data started; true for storage (2010), not weather (1991). | Reviewer | Reworded. |
| US days were UTC days (a Los Angeles day ran 4pm to 4pm). | Reviewer | Local time for US cities; Europe kept on UTC so its file is unchanged. |
| Season summary would print nan from January; pre-existing, Europe too. | Reviewer | Fixed. |
| While fixing that, I passed the time zone in the wrong position, which would have broken the next weather update for Europe as well. The Europe identical check could not catch it because every city was cached. | The US download failing with start_date=auto | Fixed before merging. |

## T5: US model and fair backtest (PR #5, 27-28 Dec 2026)

Weekly Lower 48 withdrawal on gas-weighted HDD, holidays, month effects and a level for each winter, with LNG imposed at 7 Bcf/week per Bcf/d. Fair backtest from 15 December for 14 winters; end-March forecast across 35 weather years.

| Problem | Caught by | Decision |
|---|---|---|
| The free LNG coefficient was 0.94 (1.17 once exports before February 2016 were set to zero) against a physical value of 7: winter levels absorb LNG growth together with production growth, and within winters export drops coincide with extreme cold. | Comparing the estimate with a physical prior | Imposed 7, the short-run accounting value. |
| The perfect-weather column counted autumn LNG growth twice (level fitted with LNG at September, prediction with actual LNG). It produced a +594 error for 2020-21 that I had attributed to Storm Uri and planned to fix with a cap. | Reviewer, by hand from the saved CSVs | Fixed; 2020-21 is +99. The Uri explanation and the cap were withdrawn. A synthetic-data test now fails without the fix. |
| The headline "fair beats the five-year average" relied on early winters where that average had only 2 to 4 years. | Reviewer | On the 11 comparable winters the five-year average is better (284 vs 304). The description now leads with that. |
| "Each rule has an offline test" was false: nothing tested the backtest itself. | Reviewer | Added tests for perfect-weather exactness and for fitting on earlier winters only. |
| The September LNG figure cancels out of the forecast, so "LNG held at September" described it wrongly. | Reviewer | Description corrected: the forecast assumes exports continue at their early-winter rate. |
| The forecast would crash on 29 February next winter. | Reviewer | Fixed. |
| The log said LNG counts from 2016; the code applied it from 2010. | Reviewer | Code changed to match the physics: zero before Sabine Pass. |

## Pre-publication review (28 to 29 Dec 2026)

Before posting, I had the whole repo reviewed five times by an AI model in fresh chats with no project context, asking for every claim that the code or outputs contradict. The fixes on 28 and 29 December went straight to main without a pull request; the later rounds went through pull requests.

| Problem | Caught by | Decision |
|---|---|---|
| The gate counted a ship that crossed and came back within hours, and a long AIS gap could create a crossing that never happened. | AI review | Debounce rewritten so a short return cancels the crossing, and no crossing is recorded across more than 24 hours of silence (`b2f78d2`). Laden imports went from 130 to 133. Tests added later. |
| The placebo drew random days, which breaks up the spacing between ships, so it understated chance matches. | AI review | I changed it after the review so each winter's crossing dates are shifted together. The 3-day placebo went from 52% to 60%. |
| The backtest used the capacity at the end of the winter, not on 15 December. | AI review | Uses the capacity on the stand date (`f8c8269`). The fair error moved by about 0.002 TWh; baseline regenerated deliberately. |
| I described the cluster audit as out-of-sample. The size rule was written after seeing it. | AI review | Docs now say it is in-sample. |
| The audit score could not detect a renumbered clustering, because it used the cluster numbers saved at audit time. | AI review | Audit now uses the current clusters and the script stops if the fleet no longer matches. A later review found it still wrote the fleet file before checking; it now writes only after both checks pass. |
| Nothing tested the ship tracking or the European point-in-time rules. | AI review | Tests for the gate, the one-to-one matching, the placebo shift, the normals, the trend and the training split, each checked to fail on a broken version. |
| The AGSI loader summed whatever countries were present, so a missing country-day would lower the EU total without warning. | AI review | It now stops on any gap from November 2017. The current data had none. |
| Several claims in the docs were stronger than the evidence, for example that the forecast beat persistence in all four comparable winters, and that the weather normals were not tuned. | AI review | Reworded to what the outputs and the git history show. The LNG term, the 15-year window and the trend were all chosen with the backtest visible (`99cb634`, `c61d17c`, `4c4e1d7`), so the docs now say the backtest is not out of sample on the specification. |
| The write-up explained low storage without mentioning the loss of Qatari LNG after the Strait of Hormuz closed, or the EU ban on Russian long-term LNG from 1 January 2027. | AI review | Both added, with sources. |
| The 1-in-10 band looks too narrow: the last seven winters' actual draws, taken off this year's level, end March between about 8% and 28%. | AI review | Added to the limitations. The band is not recalibrated yet. |
| The video drew ships with unknown draught as laden. | My own check | Unknown draught is now its own colour. |