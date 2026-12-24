# Actor inputs

The BuiltIn Jobs Scraper Actor (`benthepythondev/builtin-jobs-scraper`, id `t3q7x399FjpXQj0uD`) accepts five optional keys in its input object. None is required in the schema.

| Key | Type | Schema default | Schema prefill | Bounds |
| --- | --- | --- | --- | --- |
| `searchUrls` | array of strings | `[]` | `[]` | `maxItems` 20 |
| `keyword` | string | `"python"` | `python` | string |
| `location` | string | `""` | not set | string |
| `remoteOnly` | boolean | `false` | not set | boolean |
| `maxResults` | integer | `50` | 25 | 1 to 1000 |

The live input schema on 2026-12-24 lists exactly these five keys. There is no `includeDescription`, `description`, date or pagination switch.

## How the source uses each key

1. **`searchUrls`**: the source accepts an array or a single string, trims entries, keeps only non-empty strings and slices the list to the first 20. Any URL strings are passed to the fetcher; the schema says BuiltIn search URLs. When the list is non-empty, the Actor never builds a keyword URL, so `keyword` and `location` are ignored. `remoteOnly` still filters parsed rows.
2. **`keyword`**: used only when `searchUrls` is empty and at least one of `keyword`, `location` or `remoteOnly` is set. It is trimmed and URL-encoded into `?search=`.
3. **`location`**: trimmed. Used in the URL path as a city slug; also passed to the location check that inspects the page H1 and, when the heading does not mention the city, filters rows locally by city text.
4. **`remoteOnly`**: boolean. In keyword mode it adds `/remote` to the URL path and drops rows whose `is_remote` is not true. With `searchUrls` it drops non-remote rows from the parsed cards.
5. **`maxResults`**: integer, read as `int(input.get("maxResults") or 50)`. Applied per search URL. Each URL stops after 20 result pages or when a page adds no new jobs. Deduplication by `job_id` or `url` spans the whole run.

When all five keys are empty or at their defaults (`searchUrls: []`, `keyword: ""`, `location: ""`, `remoteOnly: false`), the source uses the built-in default URL `https://builtin.com/jobs?search=python`.

## URL building in keyword mode

The Actor builds `https://builtin.com/jobs[/{city-slug}][/remote]?search={keyword}`:

| Input | Built URL |
| --- | --- |
| `{"keyword": "python"}` | `https://builtin.com/jobs?search=python` |
| `{"keyword": "python", "remoteOnly": true}` | `https://builtin.com/jobs/remote?search=python` |
| `{"keyword": "data engineer", "location": "Chicago"}` | `https://builtin.com/jobs/chicago?search=data+engineer` |
| `{"keyword": "python", "location": "New York, NY", "remoteOnly": true}` | `https://builtin.com/jobs/new-york/remote?search=python` |
| `{"keyword": "python", "location": "Washington, DC"}` | `https://builtin.com/jobs/washington-dc?search=python` |

`location_slug` lowercases the location, maps `Washington, DC` (with or without punctuation) to `washington-dc`, and otherwise uses the text before the first comma with non-alphanumeric runs turned into hyphens.

## Request mapping

- Recommended call: `POST https://api.apify.com/v2/acts/benthepythondev~builtin-jobs-scraper/run-sync-get-dataset-items?timeout=300&maxTotalChargeUsd=0.00905` with a JSON body and `Authorization: Bearer $APIFY_TOKEN`.
- `maxTotalChargeUsd` belongs in the query string, never in the JSON body. Memory defaults to 512 MB (one Actor Start event); the schema range in `actor.json` is 512 to 1024 MB, so a 1024 MB run bills two start events.
- The Actor uses limited permissions (`datasets.write`), public HTTP fetches and retries failed page requests up to three times with 1 and 2 second waits. HTTP 404 stops the URL without retrying.

## Cost and cap math

Live pricing on 2026-12-24 (`PAY_PER_EVENT`, effective since `2026-08-02T09:42:00.000Z`):

| Event | Free | Bronze | Silver | Gold |
| --- | --- | --- | --- | --- |
| `apify-default-dataset-item` | `$0.003` | `$0.0027` | `$0.00255` | `$0.0024` |
| `apify-actor-start` (512 MB) | `$0.00005` | `$0.000045` | `$0.0000425` | `$0.00004` |

Free-plan cap for one keyword search is `maxResults * $0.003 + $0.00005`:

| `maxResults` | Cap |
| --- | --- |
| 3 | `$0.00905` |
| 5 | `$0.01505` |
| 10 | `$0.03005` |
| 50 | `$0.15005` |
| 100 | `$0.30005` |
| 1000 | `$3.00005` |

With N search URLs the cap is `N * maxResults * $0.003 + $0.00005` (for example 2 URLs at 3 rows each = `$0.01805`). The bundled CLI computes this automatically. The start event is charged even when the run returns only a sentinel row.

## Observed run behavior (2026-12-24, build 1.0.8)

| Input | Result | Notes |
| --- | --- | --- |
| `{"keyword":"python","maxResults":3,"remoteOnly":false}` | 3 rows, HTTP 201, about 4 seconds | Run `bkY9DDy6OTxCXQdI8`; charged 3 result events plus 1 start |
| `{"keyword":"python","remoteOnly":true,"maxResults":2}` | 2 rows, HTTP 201, about 2 seconds | Run `wQJCsjTX0C9Oy3XVm`; both rows `work_type: "Remote"`; `search` is `/jobs/remote?search=python` |
| `{"searchUrls":["https://builtin.com/jobs/dev-engineering/python"],"maxResults":2}` | 2 rows, HTTP 201, about 4 seconds | Run `Yvk0gGmDKtpHIKVcZ`; `search` equals the supplied URL |
| `{"keyword":"python","location":"Chicago","maxResults":2}` | 2 rows, HTTP 201, about 2 seconds | Run `QgnWhe6bW37CUKSnm`; `search` is `https://builtin.com/jobs/chicago?search=python`; both rows in Chicago, IL, USA |
| `{"keyword":"zzzzqqqnoresult998877xyz","maxResults":2}` | 1 sentinel row, HTTP 201, about 4 seconds | Run `ZEKnJSHH4ZF2WNQTp`; charged 1 result event; row is `{"status":"no_results","message":...}` |

Every row also carries `search`, the URL that produced it.

## Related inputs and errors

- Invalid input on the batch endpoint: the Actor has no schema rejection for malformed strings, so a non-BuiltIn URL in `searchUrls` simply returns no cards and ends as a sentinel row. Pass real BuiltIn URLs.
- Rate limits and blocks: direct requests to `builtin.com` from this host returned HTTP 403 with a Cloudflare challenge on 2026-12-24. Apify runs on the same day returned rows, so prefer the Actor over a local scraper.
- Standby mode: `APIFY_META_ORIGIN=STANDBY` serves an HTTP API that validates 1 to 20 `maxResults`, requires `keyword` or `searchUrls`, answers HTTP 400 on invalid input, 404 on no matches (not billed) and 502/504 on upstream failure. Batch and sync runs are what this skill documents.
