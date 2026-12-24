# BuiltIn Jobs Scraper: Agent Skill (SKILL.md) for coding agents

BuiltIn Jobs Scraper is an Apify Actor that reads public BuiltIn job search pages and returns one structured row per job with job ID, title, company, company profile URL, location, work type, remote flag, relative posted label, seniority, salary range, currency, direct BuiltIn job URL and the search URL that produced the row. This repository packages the Actor as a portable agent skill (`skills/builtin-jobs-scraper/SKILL.md`) so Claude Code, Cursor, Codex, Gemini CLI and other agents that load Agent Skills can pull tech hiring data for BuiltIn searches, recruiters, salary research, remote job tracking and job-board feeds without writing BuiltIn parsing code.

The skill teaches an agent when to use the Actor, which five input keys it reads, which values are valid, what a run costs today, what has been verified on the live build, how to spot the `no_results` sentinel row and how to filter returned rows locally. The bundled Python script uses only the standard library, prints JSON rows, filters by text, job ID, company, location, work type, seniority and salary range, sorts the rows and can write them to a file.

## Install

```bash
npx skills add benthepythondev00/builtin-jobs-scraper-skill --skill builtin-jobs-scraper -y
```

Requires an Apify API token in `APIFY_TOKEN` for live runs. A dry run needs no token.

## Quick start

```bash
export APIFY_TOKEN=...
python3 skills/builtin-jobs-scraper/scripts/query_builtin_jobs.py \
  --keyword python --max-results 3
```

Preview the exact request and charge cap without spending:

```bash
python3 skills/builtin-jobs-scraper/scripts/query_builtin_jobs.py \
  --keyword python --max-results 3 --dry-run
```

Search remote senior roles and sort by salary:

```bash
python3 skills/builtin-jobs-scraper/scripts/query_builtin_jobs.py \
  --keyword python --remote-only --max-results 20 \
  --seniority "Senior level" --exclude-no-results --sort salary
```

Pricing checked on the live Store record on 2026-12-24 is pay per event since 2026-08-02T09:42:00Z: `$0.003` per saved job on the Apify Free plan (`$3.00` per 1,000) plus `$0.00005` per Actor Start event at 512 MB. Higher plans pay less: Bronze `$0.0027` per job, Silver `$0.00255`, Gold `$0.0024`, with start events from `$0.000045` down to `$0.00004`. The live page shows `from $2.40 / 1,000 results`. The bundled CLI caps `maxTotalChargeUsd` at `search URLs * maxResults * $0.003 + $0.00005`, so 3 rows on one search cap at `$0.00905` and 10 rows at `$0.03005`. State the estimated cost before the first run and keep the cap.

## What does a live run return?

A live run on 2026-12-24 with `{"keyword":"python","maxResults":3,"remoteOnly":false}` returned three rows on build 1.0.8 in about four seconds, each with 14 fields: `job_id`, `title`, `company`, `company_url`, `location`, `work_type`, `is_remote`, `posted`, `seniority`, `salary_min`, `salary_max`, `salary_currency`, `url` and `search`. The first row was `13921321`, Senior Customer Engineer at Cloudflare, Remote in the United States, no salary shown.

What a run does and does not include:

- **Included:** every job card on each requested BuiltIn search page with title, company and profile URL, location text, work type, remote flag, relative posted label, seniority label, salary range when the card shows one, direct job URL and producing search URL.
- **Not included:** full descriptions, exact posting dates, applicant counts, recruiter contacts or employer-site apply URLs. The live Actor description mentions full descriptions and exact posting dates, but the input schema and build 1.0.8 output have neither.
- **`maxResults` is per search URL:** one keyword search returns up to `maxResults` rows; several `searchUrls` can return up to `maxResults` rows each. The schema range is 1 to 1000 (default 50, prefill 25).
- **`searchUrls` wins over `keyword` and `location`:** when URLs are supplied the Actor scrapes them directly; `remoteOnly` still filters rows.
- **No-results sentinel:** a zero-match run saves one row `{"status":"no_results","message":"The run finished and found no results for this input."}` and is billed as one result event.
- **Relative time only:** `posted` is a label such as `New`, `25 Minutes Ago` or `Yesterday`; sort on structured fields instead.
- **BuiltIn blocks some direct requests:** `builtin.com` answered HTTP 403 with a Cloudflare challenge from this host on 2026-12-24 while Actor runs on the same day succeeded from Apify's cloud.

## What is inside

| File | Contents |
| --- | --- |
| [skills/builtin-jobs-scraper/SKILL.md](skills/builtin-jobs-scraper/SKILL.md) | Skill instructions with YAML frontmatter (`name`, `description`, `license: MIT`), output field table, setup, cost rule, fourteen verified limits and traps, quick start, inputs, workflow and attribution. |
| [skills/builtin-jobs-scraper/scripts/query_builtin_jobs.py](skills/builtin-jobs-scraper/scripts/query_builtin_jobs.py) | Standard-library CLI: validates search URLs, keyword, location and `maxResults`, estimates cost, enforces a charge cap across search URLs, calls the Apify REST API, applies local filters and sorting, and prints or saves JSON rows. |
| [skills/builtin-jobs-scraper/references/actor-inputs.md](skills/builtin-jobs-scraper/references/actor-inputs.md) | Actor input keys, defaults, limits, URL building, request mapping, cap math and dated live run results. |
| [skills/builtin-jobs-scraper/references/output-fields.md](skills/builtin-jobs-scraper/references/output-fields.md) | All 14 fields with source, parsing and null rules, the sentinel row, three live sample rows and field notes. |
| [skills/builtin-jobs-scraper/references/builtin-data-notes.md](skills/builtin-jobs-scraper/references/builtin-data-notes.md) | BuiltIn URL patterns, card parsing, location slug rules, monitoring recipe, field limits and related Actors. |
| [skills/builtin-jobs-scraper/examples/input-python.json](skills/builtin-jobs-scraper/examples/input-python.json) | Runnable Actor input. |
| [skills/builtin-jobs-scraper/examples/real-sample-output.json](skills/builtin-jobs-scraper/examples/real-sample-output.json) | Three rows returned by a live Actor run on 2026-12-24. |
| [scripts/generate_snapshot.py](scripts/generate_snapshot.py) | Refreshes `data/actor.json` from the public Apify Store API, selects the currently effective pricing record and fails on drift with `--check`. |
| [tests/test_skill.py](tests/test_skill.py) | Offline checks for frontmatter, prose hygiene, documented traps, script validation, cost caps across URLs, local filters, sorting, dry-run CLI, snapshot contract, sample rows and prohibited links. |

## Verify locally

```bash
python3 -m unittest discover -s tests -v
python3 scripts/generate_snapshot.py --check
```

The test suite is offline. `generate_snapshot.py --check` calls the public Apify Store API and confirms the committed metadata still matches the live Actor record, including the effective pricing model and event prices.

## Data source and limits

The Actor reads public BuiltIn search pages over plain HTTP. Listings are public and need no credentials. Behaviors worth knowing before you rely on a result:

- `searchUrls` accepts up to 20 BuiltIn URLs and the source slices to the first 20. When empty, `keyword`, `location` and `remoteOnly` build one URL.
- `keyword` defaults to `python` in the schema; with no URLs, no keyword, no location and `remoteOnly: false`, the source falls back to `https://builtin.com/jobs?search=python`.
- `maxResults` is 1 to 1000 (schema default 50, prefill 25; source fallback 50) and applies per search URL.
- A zero-match run pushes one `no_results` sentinel row and is billed one result event.
- `location` is card text such as `Irving, TX, USA`, `United States` or `2 Locations`, and can be null.
- Salary fields are null unless the card shows `NNK-NNK Annually` or `NNK Annually`; a single value fills both `salary_min` and `salary_max`.
- `posted` is a relative label, not a date, and `seniority` can be null.
- Live pricing on 2026-12-24 was pay per event since 2026-08-02: `$0.003` per saved job on the Free plan plus `$0.00005` per Actor Start event.

## Attribution and live product

Built and maintained by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Run the Actor, read live pricing, or connect it through Apify MCP:

- Actor page: https://apify.com/benthepythondev/builtin-jobs-scraper
- MCP endpoint: https://mcp.apify.com/?tools=benthepythondev/builtin-jobs-scraper
- Apify Console API tokens: https://console.apify.com/account/integrations
- Related Apify Actors: [HiringCafe Scraper](https://apify.com/benthepythondev/hiring-cafe-scraper), [StepStone Scraper](https://apify.com/benthepythondev/stepstone-scraper), [The Muse Jobs Scraper](https://apify.com/benthepythondev/themuse-jobs-scraper), [Remote Jobs Aggregator](https://apify.com/benthepythondev/remote-jobs-aggregator), [ATS Jobs Aggregator](https://apify.com/benthepythondev/ats-jobs-aggregator), [Website Contact Extractor](https://apify.com/benthepythondev/website-contact-extractor)
