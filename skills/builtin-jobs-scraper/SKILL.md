---
name: builtin-jobs-scraper
description: Find and pull open tech jobs from BuiltIn through the BuiltIn Jobs Scraper Apify Actor and return structured rows with job ID, title, hiring company, company profile URL, location, Remote/Hybrid/In-Office/Onsite work type, posted-time label, seniority level, salary range, currency and direct job URL, plus the search URL that produced each row. Use for BuiltIn job search, tech hiring leads, startup jobs, engineering and product roles, remote tech jobs, salary research, hiring velocity tracking, recruiter prospect lists and job-board datasets.
license: MIT
---

# BuiltIn Jobs Scraper

## What this skill does

BuiltIn Jobs Scraper reads public BuiltIn search pages through the [BuiltIn Jobs Scraper Apify Actor](https://apify.com/benthepythondev/builtin-jobs-scraper) and returns one flat row per job: `job_id`, `title`, `company`, `company_url`, `location`, `work_type`, `is_remote`, `posted`, `seniority`, `salary_min`, `salary_max`, `salary_currency`, `url` and `search`.

The Actor fetches server-rendered BuiltIn job cards over plain HTTP and parses `data-id="job-card"` blocks. It needs no BuiltIn account, API key, browser or proxy. You supply a keyword search, a city, a remote-only flag or up to 20 BuiltIn search URLs.

Use it when a task asks for open BuiltIn jobs, hiring companies, salary bands, remote or hybrid availability or hiring signals from tech employers. It covers BuiltIn only. Other job boards have separate Actors (see Attribution).

## Output fields

| Field | Type | Meaning | Example |
| --- | --- | --- | --- |
| `job_id` | string or null | Digits parsed from the job URL | `13921321` |
| `title` | string | Job title from the card | `Senior Customer Engineer, Enterprise - South Carolina` |
| `company` | string or null | Company name, or title-cased company URL slug when the card omits it | `Cloudflare` |
| `company_url` | string or null | BuiltIn company profile URL | `https://builtin.com/company/cloudflare` |
| `location` | string or null | Location text or multi-location marker | `Irving, TX, USA` |
| `work_type` | string or null | `Remote`, `Hybrid`, `In-Office`, `Onsite` or null | `Remote` |
| `is_remote` | boolean | True only when `work_type` is `Remote` | `true` |
| `posted` | string or null | Relative label from the card, with `Reposted ` stripped | `25 Minutes Ago` |
| `seniority` | string or null | One of six level labels | `Senior level` |
| `salary_min` | integer or null | Bottom of the annual USD range when shown | `128000` |
| `salary_max` | integer or null | Top of the range; equals min for a single value | `209000` |
| `salary_currency` | string or null | `USD` when a range matched, else null | `USD` |
| `url` | string | Direct BuiltIn job URL | `https://builtin.com/job/lead-physical-ai-engineer-nvidia-newton/13677824` |
| `search` | string | Search URL that produced the row | `https://builtin.com/jobs?search=python` |

Full parsing rules, null behavior, the sentinel row and three live rows are in [references/output-fields.md](references/output-fields.md).

## Setup

1. Get an Apify API token from [Apify Console](https://console.apify.com/account/integrations) and export it as `APIFY_TOKEN`.
2. Install this skill:

```bash
npx skills add benthepythondev00/builtin-jobs-scraper-skill --skill builtin-jobs-scraper -y
```

3. Or connect to the Actor directly through the Apify MCP server:

`https://mcp.apify.com/?tools=benthepythondev/builtin-jobs-scraper`

## Cost rule

Pricing was checked against the live Store record and run metadata on 2026-12-24. The Actor is pay per event, effective since 2026-08-02T09:42:00Z: `$0.003` per saved job on the Apify Free plan (`$3.00` per 1,000) plus `$0.00005` per Actor Start event at the default 512 MB memory. Higher plans pay less: Bronze `$0.0027` per job and `$0.000045` per start, Silver `$0.00255` and `$0.0000425`, Gold `$0.0024` and `$0.00004`. The live page shows `from $2.40 / 1,000 results`. The earlier flat `$0.003` entry from 2026-07-02 is superseded.

`maxResults` applies per search URL, so the Free-plan cap is `search URLs * maxResults * $0.003 + $0.00005`: `$0.00905` for 3 rows on one search, `$0.01505` for 5, `$0.03005` for 10, `$0.15005` for 50, `$3.00005` for 1,000 and `$0.01805` for 3 rows on 2 search URLs. State the estimate before the first run and pass `maxTotalChargeUsd` in the URL query string. A zero-row run saves one `no_results` sentinel row and is billed as one result event.

## Verified limits and traps

Checked on 2026-12-24 against build `1.0.8` (`lVrrUx5jVrr95Igqc`), the live Store record, five live Actor runs and the source:

1. **No description or exact date fields exist.** The live Actor description says "Optionally fetch full descriptions and exact posting dates", but the input schema has five keys and no such switch, and rows have no description or posted-date field. `posted` is only a relative label such as `25 Minutes Ago`, `New` or `Yesterday`.
2. **README example omits `search`.** Every live row carries the 14th field `search`, the exact BuiltIn URL or keyword-built URL that produced it. Keep it to trace which segment returned each job.
3. **`searchUrls` wins over `keyword` and `location`.** When you pass URLs, the Actor scrapes those pages instead of building a search URL; `keyword` and `location` are ignored, while `remoteOnly` still filters returned rows. The source also slices the list to the first 20 URLs.
4. **`maxResults` is per search URL, not total.** With several `searchUrls` a run can return up to `maxResults` rows per URL; duplicate `job_id` or `url` values are dropped across the whole run. The schema allows 1 to 1000 (default 50, prefill 25), the source falls back to 50 when the key is missing or 0, and each URL is capped at 20 result pages.
5. **A zero-match run saves one sentinel row.** The run still finishes `SUCCEEDED` and the dataset contains `{"status":"no_results","message":"The run finished and found no results for this input."}`. It is billed as one saved job. Pass `--exclude-no-results` or check `status` before using rows.
6. **Empty input runs a Python search.** With no `searchUrls`, no `keyword`, no `location` and `remoteOnly: false`, the source falls back to `https://builtin.com/jobs?search=python`. The schema default keyword is `python`; pass `keyword: ""` for an unfiltered location or remote run.
7. **Keyword URL building uses BuiltIn path filters.** The Actor builds `/jobs[/{city-slug}][/remote]?search={keyword}`; `Washington, DC` becomes `washington-dc` and other locations use the part before the first comma lowercased with hyphens. If the page heading does not reflect the requested city, rows are filtered locally by city text.
8. **`remoteOnly` and `work_type` are keyword checks on the card text.** The parser tries `Remote`, `Hybrid`, `In-Office` then `Onsite` in that order and sets `is_remote: true` only when `work_type` is `Remote`. Check `work_type` on every row when the distinction matters.
9. **Salary fields can be null and a single value is both min and max.** The parser matches `NNK-NNK Annually` or `NNK Annually` on the card, sets `salary_currency` to `USD` only when a range matched, and otherwise leaves all three fields null. A single `150K Annually` sets both `salary_min` and `salary_max` to `150000`.
10. **`location` is not a full address.** It is the card's text after the work-type word, such as `Irving, TX, USA`, `United States` or `2 Locations`, and it can be null. Open `url` when a multi-location marker needs the complete list.
11. **`seniority` uses six fixed labels.** The parser matches `Internship`, `Entry level`, `Junior`, `Mid level`, `Senior level` or `Executive` on the card; anything else is null. `job_id` is the 5+ digit segment of the job URL, and `company` falls back to a title-cased company URL slug when the card omits a name.
12. **Standby HTTP mode differs from batch runs.** The Actor's Standby endpoint accepts 1 to 20 `maxResults`, returns HTTP 400 for invalid input, HTTP 404 for no matches (not billed) and HTTP 502/504 for upstream failure, while batch runs return the sentinel row. This skill covers batch and synchronous runs.
13. **BuiltIn blocks plain requests from some data centers.** Direct `builtin.com` requests from this host answered HTTP 403 with a Cloudflare challenge on 2026-12-24, while five Actor runs on the same day succeeded from Apify's cloud. Use the Actor instead of a direct scraper.
14. **Live checks cost about `$0.033` at Free-plan rates.** Five live Actor runs and one bundled CLI run on 2026-12-24 verified the 14 fields, the default search, remote filtering, search URLs, location URL building and the sentinel row. Sample rows are historical and postings rotate.

## Quick start with the bundled script

The script uses only the Python standard library.

```bash
export APIFY_TOKEN=...
python3 skills/builtin-jobs-scraper/scripts/query_builtin_jobs.py \
  --keyword python --max-results 3
```

Preview the request and charge cap without spending:

```bash
python3 skills/builtin-jobs-scraper/scripts/query_builtin_jobs.py \
  --keyword python --max-results 3 --dry-run
```

Search remote Python roles and keep senior rows with a salary cap:

```bash
python3 skills/builtin-jobs-scraper/scripts/query_builtin_jobs.py \
  --keyword python --remote-only --max-results 20 \
  --seniority "Senior level" --contains engineer \
  --exclude-no-results --sort salary
```

Use one or more BuiltIn search URLs (up to 20):

```bash
python3 skills/builtin-jobs-scraper/scripts/query_builtin_jobs.py \
  --search-url "https://builtin.com/jobs/dev-engineering/python" \
  --search-url "https://builtin.com/jobs/remote?search=python" \
  --max-results 10 --exclude-no-results
```

Useful flags: `--search-url` (repeatable, max 20), `--keyword` (default `python`), `--location`, `--remote-only`, `--max-results` (1 to 1000, default 5), `--contains`, `--job-id`, `--filter-company`, `--location-contains`, `--work-type`, `--seniority`, `--min-salary`, `--max-salary`, `--exclude-no-results`, `--sort` (`title`, `company`, `location`, `salary`), `--max-charge-usd`, `--timeout`, `--output`, `--token`. Run `--help` for the full list. Local filters inspect rows the Actor returned and never change the request.

## Actor inputs

The Actor reads five optional keys (see [references/actor-inputs.md](references/actor-inputs.md)):

| Key | Type | Default | Notes |
| --- | --- | --- | --- |
| `searchUrls` | array of strings | `[]` | Up to 20 BuiltIn URLs. Wins over `keyword` and `location`; `remoteOnly` still applies. |
| `keyword` | string | `"python"` | Search keyword or role; empty string with no URLs and no location falls back to the Python search. |
| `location` | string | `""` | City or hub slug source, e.g. `Chicago`, `San Francisco`, `New York, NY`. |
| `remoteOnly` | boolean | `false` | Keeps rows whose computed `work_type` is `Remote`. |
| `maxResults` | integer | `50` | Schema default 50, prefill 25, range 1 to 1000. Applied per search URL; source fallback 50 when missing or 0. |

Direct synchronous API example:

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~builtin-jobs-scraper/run-sync-get-dataset-items?timeout=300&maxTotalChargeUsd=0.00905" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"keyword":"python","maxResults":3,"remoteOnly":false}'
```

`maxTotalChargeUsd` goes in the URL query string, never in the JSON body. See [references/builtin-data-notes.md](references/builtin-data-notes.md) for URL building, card parsing, location slugs, monitoring and field limits.

## Workflow

1. Choose the narrowest input: a `keyword` plus optional `location` and `remoteOnly`, or exact BuiltIn search URLs when BuiltIn filters you need are not exposed as Actor inputs.
2. State the cost estimate and keep the `maxTotalChargeUsd` cap. With `searchUrls`, multiply `maxResults` by the number of URLs.
3. Run the Actor and check for the `no_results` sentinel row or unexpected duplicates.
4. Key rows on `job_id` when present, else `url`. Keep `search` to trace the segment that produced each row.
5. Treat `posted` as relative text and `salary_*` as nullable. Filter or sort on structured fields rather than parsing relative dates into exact timestamps.
6. For monitoring, create one Apify Task per segment and compare runs by `job_id` on `title`, `company`, `location`, `work_type`, `seniority` and salary fields.

## References

- [references/actor-inputs.md](references/actor-inputs.md): input keys, defaults, limits, request mapping, filters, retries, sentinel and live checks.
- [references/output-fields.md](references/output-fields.md): all 14 fields with source, parsing, null handling, the sentinel row and sample rows.
- [references/builtin-data-notes.md](references/builtin-data-notes.md): BuiltIn URL patterns, card parsing, location slugs, work types, salary and seniority rules, monitoring recipe and limits.
- [examples/input-python.json](examples/input-python.json): runnable Actor input.
- [examples/real-sample-output.json](examples/real-sample-output.json): three rows returned by a live Actor run on 2026-12-24.

## Attribution

Built by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Live Actor, pricing and input schema: [BuiltIn Jobs Scraper on Apify](https://apify.com/benthepythondev/builtin-jobs-scraper). Related Apify Actors checked live on 2026-12-24: [HiringCafe Scraper](https://apify.com/benthepythondev/hiring-cafe-scraper), [StepStone Scraper](https://apify.com/benthepythondev/stepstone-scraper), [The Muse Jobs Scraper](https://apify.com/benthepythondev/themuse-jobs-scraper), [Remote Jobs Aggregator](https://apify.com/benthepythondev/remote-jobs-aggregator), [ATS Jobs Aggregator](https://apify.com/benthepythondev/ats-jobs-aggregator), [Website Contact Extractor](https://apify.com/benthepythondev/website-contact-extractor).
