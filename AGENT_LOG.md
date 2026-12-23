# Agent Log

How AI agents were used on eu-gas-balance, and what went wrong. Agents work from written briefs in their own git worktrees and branch, they cannot edit existing tests and never commit. I personally review, commit and merge everything. A read-only reviewer subagent (Read, Grep, Glob) checks each pull request for lookahead bias, unit errors, double counting and train/test leakage.

## T3L EIA weekly US storage loader (PR #1, 23 Dec 2026)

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