# BuiltIn data notes

## Source and fetch method

- BuiltIn (https://builtin.com) is a tech and startup job board. Search pages are server-rendered HTML job cards marked `data-id="job-card"`.
- The Actor sends a desktop Chrome user agent to `https://builtin.com/jobs...` over plain HTTP via `httpx`, waits 25 seconds per request, follows redirects, retries other than 200/404 up to three times with 1 and 2 second waits, strips `script`, `style` and `noscript` nodes, then parses cards with `lxml`.
- No BuiltIn login, cookie, browser, proxy or API key is needed by the Actor.
- BuiltIn protects some hosts: on 2026-12-24 direct `curl` requests from this VPS to `https://builtin.com/jobs?search=python` and `https://builtin.com/jobs/remote?search=python` answered HTTP 403 with a Cloudflare challenge page (`Just a moment...`). Five Actor runs from Apify's cloud succeeded the same day. Do not replace the Actor with a local scraper.

## URL patterns

The Actor builds keyword searches as `https://builtin.com/jobs[/{city-slug}][/remote]?search={keyword}` and paginates by setting `page=N` in the query string. Multi-word keywords use `+` encoding (`search=data+engineer`).

| BuiltIn path | Meaning |
| --- | --- |
| `/jobs?search=python` | Keyword search across all locations |
| `/jobs/remote?search=python` | Keyword search filtered to remote |
| `/jobs/chicago?search=python` | Keyword search in the Chicago hub |
| `/jobs/new-york/remote?search=python` | Keyword search in New York, remote only |
| `/jobs/dev-engineering/python` | Category path used as an exact `searchUrls` example |

You can pass any BuiltIn search URL you built in the browser, including filters the Actor does not expose as input keys, by putting it in `searchUrls`.

## Card parsing rules

- **Work type:** the card text is checked for `Remote`, `Hybrid`, `In-Office`, `Onsite` in that order; the first hit wins and `is_remote` is true only for `Remote`.
- **Location:** after the work-type word the parser looks for a city/state ending in `, USA`, `United States` or `N Locations`; it also matches `\d+ Locations?` anywhere on the card. City-only or foreign locations that do not fit may return null.
- **Salary:** matches `NNK-NNK Annually` or `NNK Annually` and multiplies by 1000. `salary_currency` is `USD` only when a match exists; otherwise all three salary fields are null.
- **Seniority:** one of `Internship`, `Entry level`, `Junior`, `Mid level`, `Senior level`, `Executive`.
- **Posted:** relative text such as `New`, `Yesterday`, `4 Hours Ago`, `2 Days Ago`; a leading `Reposted ` is stripped.
- **Job ID:** the first path number with at least 5 digits. Job URLs look like `https://builtin.com/job/{slug}/{job_id}`.
- **Deduplication:** across all URLs and pages in one run, a row is skipped when its `job_id` (or `url` when no ID) was already saved. `maxResults` counts saved rows per search URL.

## Location filtering in keyword mode

When the Actor builds a keyword URL with `location`, it also checks the page H1. If the H1 does not mention the requested city (for example because BuiltIn redirected to a general jobs page), rows are kept only when the city text appears in `location`. This is a fallback, not a guarantee that every row is in that city. Always inspect `location`.

## Monitoring recipe

1. Create one Apify Task per segment: keyword, city and remote flag, or a fixed `searchUrls` list.
2. Schedule the Task daily at a low `maxResults` and cap spend with `maxTotalChargeUsd`.
3. On each run, compare rows by `job_id` on `title`, `company`, `location`, `work_type`, `seniority` and salary fields to spot new and changed postings.
4. Keep `search` in the stored row so you know which segment produced it, and treat `posted` as relative text from the card.
5. Drop `status: "no_results"` rows before diffing.

## Field fit and limits

- **Included:** title, company name and profile URL, location text, work type and remote flag, relative posted label, seniority label, annual USD salary range when shown, direct BuiltIn URL and producing search URL.
- **Not included:** full job descriptions, exact posting dates, applicants, company size or funding, recruiter contacts, apply URLs on the employer site. The live Actor description mentions full descriptions and exact posting dates, but the schema and build 1.0.8 output have neither.
- **Freshness:** every row is fetched live during the run. Listings rotate quickly.
- **Rights:** BuiltIn job listings are public pages. Keep job URLs and attribution and review BuiltIn terms and applicable law before republishing bulk rows.

## Related Actors (checked live 2026-12-24)

- [HiringCafe Scraper](https://apify.com/benthepythondev/hiring-cafe-scraper)
- [StepStone Scraper](https://apify.com/benthepythondev/stepstone-scraper)
- [The Muse Jobs Scraper](https://apify.com/benthepythondev/themuse-jobs-scraper)
- [Remote Jobs Aggregator](https://apify.com/benthepythondev/remote-jobs-aggregator)
- [ATS Jobs Aggregator](https://apify.com/benthepythondev/ats-jobs-aggregator)
- [Website Contact Extractor](https://apify.com/benthepythondev/website-contact-extractor)
