# Output fields

Every job row returned by the BuiltIn Jobs Scraper Actor has the same 14 keys, or is the single `no_results` sentinel row. Values come from the parsed `data-id="job-card"` block; missing values are `null`, never guessed.

| Field | Type | Source and parsing | Null behavior |
| --- | --- | --- | --- |
| `job_id` | string or null | First 5+ digit path segment matched by `/(\d{5,})(?:$|[/?#])` in the job URL | null when the URL has no numeric ID |
| `title` | string | Text of `a[data-id="job-card-title"]`, else text of the first `a[href*="/job/"]` | Card is skipped when no title or URL is found |
| `company` | string or null | Text of `[data-id="company-title"]`, else the `company-title` link text, else a title-cased company URL slug (words of 3 or fewer letters uppercased) | null when the card has no company link |
| `company_url` | string or null | `a[data-id="company-title"]` href or first `a[href*="/company/"]` href, made absolute against `https://builtin.com` | null when no company link |
| `location` | string or null | Regex after a work-type word: city/state + `USA`, `United States` or `N Locations`; falls back to `\d+ Locations?` anywhere in the card text | null when the card shows no recognizable location |
| `work_type` | string or null | First match among `Remote`, `Hybrid`, `In-Office`, `Onsite` on the card text, in that order | null when none appears |
| `is_remote` | boolean | True only when `work_type` lowercases to `remote` | Always a boolean |
| `posted` | string or null | Relative time regex (`New`, `Yesterday`, `N Minutes/Hours/Days/Weeks/Months Ago`), with a leading `Reposted ` stripped | null when no relative label is present |
| `seniority` | string or null | First match of `Internship`, `Entry level`, `Junior`, `Mid level`, `Senior level`, `Executive` on the card text | null when no label matches |
| `salary_min` | integer or null | Lower number of `NNK-NNK Annually` multiplied by 1000; for `NNK Annually` equal to `salary_max` | null when no salary pattern matches |
| `salary_max` | integer or null | Upper number multiplied by 1000, or the single value | null when no salary pattern matches |
| `salary_currency` | string or null | `USD` whenever the salary regex matches | null when no salary pattern matches |
| `url` | string | Job card title href made absolute against `https://builtin.com` | Card is skipped when absent |
| `search` | string | Search URL that produced the row: the user's `searchUrls` entry or the URL built from `keyword`, `location` and `remoteOnly` | Always present |

## Sentinel row

When a run saves no job rows, the Actor pushes one row so the run still ends `SUCCEEDED`:

```json
{
  "status": "no_results",
  "message": "The run finished and found no results for this input."
}
```

It has only `status` and `message`, and it counts as one result event on the bill. Check for `status` before treating a row as a job, or use the bundled CLI flag `--exclude-no-results`.

## Live sample rows (2026-12-24)

Returned by run `bkY9DDy6OTxCXQdI8` on build 1.0.8 with input `{"keyword":"python","maxResults":3,"remoteOnly":false}`:

```json
[
  {
    "job_id": "13921321",
    "title": "Senior Customer Engineer, Enterprise - South Carolina",
    "company": "Cloudflare",
    "company_url": "https://builtin.com/company/cloudflare",
    "location": "United States",
    "work_type": "Remote",
    "is_remote": true,
    "posted": "25 Minutes Ago",
    "seniority": "Senior level",
    "salary_min": null,
    "salary_max": null,
    "salary_currency": null,
    "url": "https://builtin.com/job/senior-customer-engineer-enterprise-south-carolina/13921321",
    "search": "https://builtin.com/jobs?search=python"
  },
  {
    "job_id": "13677824",
    "title": "Lead Physical AI Engineer (NVIDIA Newton)",
    "company": "Caterpillar",
    "company_url": "https://builtin.com/company/caterpillar",
    "location": "Irving, TX, USA",
    "work_type": "Hybrid",
    "is_remote": false,
    "posted": "New",
    "seniority": "Senior level",
    "salary_min": 128000,
    "salary_max": 209000,
    "salary_currency": "USD",
    "url": "https://builtin.com/job/lead-physical-ai-engineer-nvidia-newton/13677824",
    "search": "https://builtin.com/jobs?search=python"
  },
  {
    "job_id": "13921303",
    "title": "Senior Simulation Infrastructure Engineer",
    "company": "Caterpillar",
    "company_url": "https://builtin.com/company/caterpillar",
    "location": "Irving, TX, USA",
    "work_type": "Hybrid",
    "is_remote": false,
    "posted": "25 Minutes Ago",
    "seniority": "Senior level",
    "salary_min": 113000,
    "salary_max": 183000,
    "salary_currency": "USD",
    "url": "https://builtin.com/job/senior-simulation-infrastructure-engineer/13921303",
    "search": "https://builtin.com/jobs?search=python"
  }
]
```

A remote-only run (`wQJCsjTX0C9Oy3XVm`, input `{"keyword":"python","remoteOnly":true,"maxResults":2}`) returned two Remote rows: `13921321` (Cloudflare, location `United States`) and `13921136` (Deepgram, location `2 Locations`, salary 149000 to 338000, `seniority: null`) with `search: "https://builtin.com/jobs/remote?search=python"`.

## Field notes

- `posted` is relative text captured when the Actor ran (`New`, `25 Minutes Ago`, `Yesterday`), not an exact timestamp. Do not sort by it as a date.
- `seniority` can be null (the Deepgram row above), and `salary_*` is null for many cards.
- `location` is card text, not a normalized city/state/country breakdown. Multi-location jobs appear as `2 Locations` or `3 Locations`.
- `title` sometimes carries a trailing space or extra location text from the card. Normalize whitespace before matching titles.
- `search` is the only field that tells you which search URL or keyword query produced a row; deduplication across URLs uses `job_id` or `url`.
- All rows are live BuiltIn listings. They rotate, so the sample rows are historical output.
