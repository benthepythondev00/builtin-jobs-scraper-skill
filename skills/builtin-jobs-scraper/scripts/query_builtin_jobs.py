#!/usr/bin/env python3
"""Run the BuiltIn Jobs Scraper Apify Actor from the command line.

Standard library only. Prints job rows as JSON. Use --dry-run to see the
exact request and charge cap without making a call. Local filters run after
the Actor returns rows and do not add cost.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

ACTOR = "benthepythondev~builtin-jobs-scraper"
API_BASE = "https://api.apify.com/v2"
# Live Store pricing on 2026-12-24: PAY_PER_EVENT since 2026-08-02 with the
# Apify Free plan at $0.003 per saved job and $0.00005 per Actor Start event.
# Bronze, Silver and Gold plans pay less per event; this cap stays safe on
# the Free plan. maxResults applies per search URL, so the cap covers every
# search URL supplied.
# shortcut: fixed Free-plan rates, refresh when the live pricing record changes.
PRICE_PER_RESULT_USD = 0.003
START_PRICE_USD = 0.00005
MAX_RESULTS_LIMIT = 1000
MAX_SEARCH_URLS = 20
MAX_KEYWORD_LEN = 200
MAX_LOCATION_LEN = 100


def _validate_search_url(raw: str) -> str:
    url = str(raw).strip()
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in ("http", "https") or host not in ("builtin.com", "www.builtin.com"):
        raise ValueError(
            f"--search-url must be a BuiltIn search URL like "
            f"https://builtin.com/jobs/remote?search=python, got {raw!r}"
        )
    return url


def build_payload(args: argparse.Namespace) -> dict:
    search_urls: list[str] = []
    for raw in args.search_urls or []:
        url = _validate_search_url(raw)
        if url not in search_urls:
            search_urls.append(url)
    if len(search_urls) > MAX_SEARCH_URLS:
        raise ValueError(
            f"--search-url accepts at most {MAX_SEARCH_URLS} URLs; the Actor input "
            "schema rejects longer lists and the source ignores entries after 20"
        )

    keyword = (args.keyword or "").strip()
    if len(keyword) > MAX_KEYWORD_LEN:
        raise ValueError(f"--keyword must be at most {MAX_KEYWORD_LEN} characters")

    location = (args.location or "").strip()
    if len(location) > MAX_LOCATION_LEN:
        raise ValueError(f"--location must be at most {MAX_LOCATION_LEN} characters")

    if not 1 <= args.max_results <= MAX_RESULTS_LIMIT:
        raise ValueError(
            f"--max-results must be between 1 and {MAX_RESULTS_LIMIT}; the Actor "
            "input schema rejects values outside that range"
        )

    return {
        "searchUrls": search_urls,
        "keyword": keyword,
        "location": location,
        "remoteOnly": bool(args.remote_only),
        "maxResults": args.max_results,
    }


def effective_searches(payload: dict) -> int:
    """The Actor applies maxResults per search URL."""
    return max(1, len(payload.get("searchUrls") or []))


def cost_cap(payload: dict, max_charge_usd: float | None) -> float:
    if max_charge_usd is not None:
        if max_charge_usd <= 0:
            raise ValueError("--max-charge-usd must be greater than 0")
        return round(max_charge_usd, 5)
    rows = effective_searches(payload) * payload["maxResults"]
    estimate = rows * PRICE_PER_RESULT_USD + START_PRICE_USD
    return round(max(START_PRICE_USD, estimate), 5)


def _text(value) -> str:
    if isinstance(value, list):
        return " ".join(str(item) for item in value)
    return str(value or "")


def _salary_value(row: dict):
    value = row.get("salary_max")
    if value is None:
        value = row.get("salary_min")
    return value


def local_filters(
    rows: list,
    contains: str = "",
    job_id: str = "",
    filter_company: str = "",
    location_contains: str = "",
    work_type: str = "",
    seniority: str = "",
    min_salary: int | None = None,
    max_salary: int | None = None,
    exclude_no_results: bool = False,
    sort: str = "",
) -> list:
    needle = (contains or "").strip().lower()
    wanted_id = (job_id or "").strip()
    wanted_company = (filter_company or "").strip().lower()
    location_needle = (location_contains or "").strip().lower()
    wanted_type = (work_type or "").strip().lower()
    wanted_seniority = (seniority or "").strip().lower()

    kept = []
    for row in rows:
        is_sentinel = row.get("status") == "no_results"
        if exclude_no_results and is_sentinel:
            continue
        if wanted_id and str(row.get("job_id") or "") != wanted_id:
            continue
        if wanted_company and str(row.get("company") or "").lower() != wanted_company:
            continue
        if needle and not is_sentinel:
            haystack = " ".join(
                _text(row.get(key))
                for key in ("title", "company", "location", "work_type", "seniority")
            ).lower()
            if needle not in haystack:
                continue
        if wanted_id or wanted_company or needle:
            if is_sentinel:
                continue
        if location_needle and location_needle not in str(row.get("location") or "").lower():
            continue
        if wanted_type and str(row.get("work_type") or "").lower() != wanted_type:
            continue
        if wanted_seniority and str(row.get("seniority") or "").lower() != wanted_seniority:
            continue
        if min_salary is not None:
            high = row.get("salary_max")
            if high is None:
                high = row.get("salary_min")
            if high is None or high < min_salary:
                continue
        if max_salary is not None:
            low = row.get("salary_min")
            if low is None:
                low = row.get("salary_max")
            if low is None or low > max_salary:
                continue
        kept.append(row)

    sentinels = [row for row in kept if row.get("status") == "no_results"]
    normal = [row for row in kept if row.get("status") != "no_results"]

    if sort == "title":
        normal.sort(key=lambda row: str(row.get("title") or "").lower())
    elif sort == "company":
        normal.sort(key=lambda row: (
            str(row.get("company") or "").lower(),
            str(row.get("title") or "").lower(),
        ))
    elif sort == "location":
        normal.sort(key=lambda row: str(row.get("location") or "").lower())
    elif sort == "salary":
        paid = [row for row in normal if _salary_value(row) is not None]
        unpaid = [row for row in normal if _salary_value(row) is None]
        paid.sort(key=lambda row: _salary_value(row), reverse=True)
        unpaid.sort(key=lambda row: str(row.get("title") or "").lower())
        normal = paid + unpaid
    return normal + sentinels


def run_request(
    payload: dict,
    cap: float,
    timeout: int,
    token: str,
    base: str = API_BASE,
) -> list:
    query = urllib.parse.urlencode({"timeout": timeout, "maxTotalChargeUsd": cap})
    url = f"{base}/acts/{ACTOR}/run-sync-get-dataset-items?{query}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "builtin-jobs-scraper-skill/1.0",
            "X-IE-Probe": "1",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout + 30) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:600]
        raise RuntimeError(f"Apify API HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify API request failed: {exc.reason}") from exc
    data = json.loads(body) if body.strip() else []
    if not isinstance(data, list):
        raise RuntimeError(f"unexpected Apify response: {body[:400]}")
    return data


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Run the BuiltIn Jobs Scraper Apify Actor and print JSON job rows.",
        epilog=(
            "Cost: the live Store pricing record on 2026-12-24 is PAY_PER_EVENT "
            "since 2026-08-02: $0.003 per saved job on the Apify Free plan plus a "
            "$0.00005 Actor Start event ($0.0027 / $0.000045 on Bronze, "
            "$0.00255 / $0.0000425 on Silver, $0.0024 / $0.00004 on Gold). "
            "maxResults is per search URL, so the default maxTotalChargeUsd cap "
            "covers every URL passed to --search-url. A zero-row run pushes one "
            "no_results sentinel row and is charged one result event."
        ),
    )
    p.add_argument("--search-url", action="append", default=[],
                   help="BuiltIn search URL to scrape exactly, e.g. 'https://builtin.com/jobs/remote?search=python'. Repeat for several URLs (max 20). When set, the Actor ignores --keyword and --location but still applies --remote-only.")
    p.add_argument("--keyword", default="python",
                   help="Search keyword or role for keyword searches (default 'python'; pass '' to search without a keyword).")
    p.add_argument("--location", default="",
                   help="Optional BuiltIn city or hub filter, e.g. 'Chicago' or 'New York, NY'.")
    p.add_argument("--remote-only", action="store_true",
                   help="Keep only jobs whose work_type is Remote.")
    p.add_argument("--max-results", type=int, default=5,
                   help="Maximum job rows per search URL (1-1000, default 5; the Actor schema default is 50 with prefill 25).")
    p.add_argument("--contains", default="",
                   help="Local filter: keep rows whose title, company, location, work type or seniority contain this text.")
    p.add_argument("--job-id", default="",
                   help="Local filter: keep the row with this exact job_id.")
    p.add_argument("--filter-company", default="",
                   help="Local filter: keep rows whose company name matches exactly.")
    p.add_argument("--location-contains", default="",
                   help="Local filter: keep rows whose location contains this text.")
    p.add_argument("--work-type", default="",
                   choices=["", "Remote", "Hybrid", "In-Office", "Onsite"],
                   help="Local filter: keep rows with this exact work_type value.")
    p.add_argument("--seniority", default="",
                   choices=["", "Internship", "Entry level", "Junior", "Mid level", "Senior level", "Executive"],
                   help="Local filter: keep rows with this exact seniority value.")
    p.add_argument("--min-salary", type=int,
                   help="Local filter: keep rows whose top salary (salary_max, else salary_min) is at least this USD amount.")
    p.add_argument("--max-salary", type=int,
                   help="Local filter: keep rows whose bottom salary (salary_min, else salary_max) is at most this USD amount.")
    p.add_argument("--exclude-no-results", action="store_true",
                   help="Local filter: drop the no_results sentinel row.")
    p.add_argument("--sort", default="", choices=["", "title", "company", "location", "salary"],
                   help="Local sort order; salary sorts by salary_max descending with rows without salary last.")
    p.add_argument("--max-charge-usd", type=float,
                   help="Explicit maxTotalChargeUsd cap. Default is effective searches * maxResults * $0.003 + $0.00005.")
    p.add_argument("--timeout", type=int, default=300,
                   help="Apify run timeout in seconds (default 300).")
    p.add_argument("--token", default=None,
                   help="Apify API token. Defaults to the APIFY_TOKEN environment variable.")
    p.add_argument("--dry-run", action="store_true",
                   help="Print the request body and cost cap without calling Apify.")
    p.add_argument("--output", default=None,
                   help="Write the returned JSON rows to this file.")
    args = p.parse_args(argv)
    args.search_urls = list(args.search_url or [])
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        payload = build_payload(args)
        cap = cost_cap(payload, args.max_charge_usd)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    searches = effective_searches(payload)
    estimate = round(
        searches * payload["maxResults"] * PRICE_PER_RESULT_USD + START_PRICE_USD, 5
    )

    if args.dry_run:
        print(json.dumps({
            "dry_run": True,
            "actor": ACTOR,
            "body": payload,
            "effective_searches": searches,
            "max_total_charge_usd": cap,
            "estimated_cost_usd": estimate,
            "local_filters": {
                "contains": (args.contains or "").strip(),
                "job_id": (args.job_id or "").strip(),
                "filter_company": (args.filter_company or "").strip(),
                "location_contains": (args.location_contains or "").strip(),
                "work_type": args.work_type,
                "seniority": args.seniority,
                "min_salary": args.min_salary,
                "max_salary": args.max_salary,
                "exclude_no_results": bool(args.exclude_no_results),
                "sort": args.sort,
            },
            "note": (
                "The live Store pricing record on 2026-12-24 is PAY_PER_EVENT "
                "since 2026-08-02: $0.003 per saved job on the Apify Free plan "
                "plus a $0.00005 Actor Start event ($0.0027 / $0.000045 on "
                "Bronze, $0.00255 / $0.0000425 on Silver, $0.0024 / $0.00004 on "
                "Gold). maxResults applies per search URL and the cap covers "
                "every URL supplied. A zero-row run pushes one no_results "
                "sentinel row and is charged one result event. Local filters run "
                "after the paid Actor call and do not add cost."
            ),
        }, indent=2))
        return 0

    token = args.token or os.environ.get("APIFY_TOKEN")
    if not token:
        print("error: set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2
    try:
        rows = run_request(payload, cap, args.timeout, token)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    raw_count = len(rows)
    rows = local_filters(
        rows,
        contains=args.contains,
        job_id=args.job_id,
        filter_company=args.filter_company,
        location_contains=args.location_contains,
        work_type=args.work_type,
        seniority=args.seniority,
        min_salary=args.min_salary,
        max_salary=args.max_salary,
        exclude_no_results=args.exclude_no_results,
        sort=args.sort,
    )
    if raw_count == 0:
        print(
            "warning: the Actor returned 0 rows; a zero-match run normally "
            "returns one no_results sentinel row",
            file=sys.stderr,
        )
    elif any(row.get("status") == "no_results" for row in rows):
        print(
            "note: the Actor returned a no_results sentinel row; pass "
            "--exclude-no-results to drop it",
            file=sys.stderr,
        )
    text = json.dumps(rows, indent=2, ensure_ascii=False)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"wrote {len(rows)} rows to {args.output}", file=sys.stderr)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
