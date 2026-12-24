"""Offline tests for the BuiltIn Jobs Scraper agent skill package."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "builtin-jobs-scraper"
SKILL_MD = SKILL_DIR / "SKILL.md"
SCRIPT = SKILL_DIR / "scripts" / "query_builtin_jobs.py"
ACTOR_URL = "https://apify.com/benthepythondev/builtin-jobs-scraper"
MCP_URL = "https://mcp.apify.com/?tools=benthepythondev/builtin-jobs-scraper"
BASE_FIELDS = {
    "job_id", "title", "company", "company_url", "location", "work_type",
    "is_remote", "posted", "seniority", "salary_min", "salary_max",
    "salary_currency", "url", "search",
}
PROHIBITED = (
    "github.io", "checkout.stripe.com", "buy.stripe.com", "gumroad.com",
    "rapidapi.com", "paypal.com", "api.market", "whop.com", "apify.actor",
)

sys.path.insert(0, str(SKILL_DIR / "scripts"))
sys.path.insert(0, str(ROOT / "scripts"))
import query_builtin_jobs as q  # noqa: E402
import generate_snapshot as gs  # noqa: E402


class FrontmatterTests(unittest.TestCase):
    def setUp(self):
        self.text = SKILL_MD.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", self.text, re.S)
        self.assertIsNotNone(m, "SKILL.md must start with YAML frontmatter")
        self.meta = {}
        for line in m.group(1).splitlines():
            key, _, value = line.partition(":")
            self.meta[key.strip()] = value.strip()
        self.body = m.group(2)

    def test_name_format(self):
        self.assertEqual(self.meta.get("name"), "builtin-jobs-scraper")
        self.assertRegex(self.meta["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(self.meta["name"]), 64)

    def test_description(self):
        desc = self.meta.get("description", "")
        self.assertTrue(20 <= len(desc) <= 1024, len(desc))
        for word in ("BuiltIn", "jobs", "remote", "salary", "Apify"):
            self.assertIn(word, desc)

    def test_license(self):
        self.assertEqual(self.meta.get("license"), "MIT")
        self.assertIn("MIT License", (ROOT / "LICENSE").read_text(encoding="utf-8"))

    def test_progressive_disclosure(self):
        self.assertLess(len(self.text.splitlines()), 220)
        self.assertIn("references/actor-inputs.md", self.body)
        self.assertIn("references/output-fields.md", self.body)
        self.assertIn("references/builtin-data-notes.md", self.body)
        self.assertIn("examples/real-sample-output.json", self.body)
        self.assertIn("examples/input-python.json", self.body)

    def test_public_prose_hygiene(self):
        for path in [
            SKILL_MD,
            ROOT / "README.md",
            ROOT / "llms.txt",
            SKILL_DIR / "references" / "actor-inputs.md",
            SKILL_DIR / "references" / "output-fields.md",
            SKILL_DIR / "references" / "builtin-data-notes.md",
        ]:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, f"em dash in {path.name}")
            self.assertNotIn("\u2013", text, f"en dash in {path.name}")
            low = text.lower()
            for bad in PROHIBITED:
                self.assertNotIn(bad, low, f"{bad} in {path.name}")

    def test_attribution_and_cost(self):
        self.assertIn(ACTOR_URL, self.text)
        self.assertIn(MCP_URL, self.text)
        self.assertIn("0.003", self.text)
        self.assertIn("maxTotalChargeUsd", self.text)
        self.assertIn("2026-12-24", self.text)
        self.assertIn("maxResults", self.text)
        self.assertIn("searchUrls", self.text)
        self.assertIn("remoteOnly", self.text)
        self.assertIn("keyword", self.text)

    def test_documented_input_traps(self):
        refs = (SKILL_DIR / "references" / "actor-inputs.md").read_text(encoding="utf-8")
        notes = (SKILL_DIR / "references" / "builtin-data-notes.md").read_text(encoding="utf-8")
        out = (SKILL_DIR / "references" / "output-fields.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for text in (self.body, refs, readme):
            self.assertIn("maxResults", text)
            self.assertIn("searchUrls", text)
            self.assertIn("no_results", text)
        self.assertIn("zzzzqqqnoresult998877xyz", refs)
        self.assertIn("Cloudflare", refs)
        self.assertIn("Standby", refs)
        self.assertIn("1000", refs)
        self.assertIn("builtin.com/jobs/chicago", refs)
        self.assertIn("washington-dc", refs)
        self.assertIn("403", refs)
        self.assertIn("Cloudflare challenge", refs)
        self.assertIn("data-id=\"job-card\"", notes)
        self.assertIn("NNK-NNK Annually", out)
        self.assertIn("no_results", out)
        self.assertIn("13921321", out)
        self.assertIn("search", out)

    def test_output_field_table_covers_all_fields(self):
        out = (SKILL_DIR / "references" / "output-fields.md").read_text(encoding="utf-8")
        skill = self.body
        for field in BASE_FIELDS:
            self.assertIn(f"`{field}`", out, field)
            self.assertIn(f"`{field}`", skill, field)


class ScriptTests(unittest.TestCase):
    def args(self, **over):
        base = dict(
            search_urls=[], keyword="python", location="",
            remote_only=False, max_results=3, contains="", job_id="",
            filter_company="", location_contains="", work_type="",
            seniority="", min_salary=None, max_salary=None,
            exclude_no_results=False, sort="", max_charge_usd=None,
            timeout=300, token=None, dry_run=True, output=None,
        )
        base.update(over)
        return argparse.Namespace(**base)

    def test_payload_and_validation(self):
        self.assertEqual(q.build_payload(self.args()), {
            "searchUrls": [],
            "keyword": "python",
            "location": "",
            "remoteOnly": False,
            "maxResults": 3,
        })
        self.assertEqual(q.build_payload(self.args(
            search_urls=[" https://builtin.com/jobs/dev-engineering/python ",
                         "https://www.builtin.com/jobs/remote?search=python",
                         "https://builtin.com/jobs/dev-engineering/python"],
            keyword="  data engineer ",
            location="  Chicago  ",
            remote_only=True,
            max_results=1000,
        )), {
            "searchUrls": [
                "https://builtin.com/jobs/dev-engineering/python",
                "https://www.builtin.com/jobs/remote?search=python",
            ],
            "keyword": "data engineer",
            "location": "Chicago",
            "remoteOnly": True,
            "maxResults": 1000,
        })
        for bad in (
            dict(search_urls=["https://example.com/jobs"]),
            dict(search_urls=["not a url"]),
            dict(search_urls=[f"https://builtin.com/jobs/{i}" for i in range(21)]),
            dict(max_results=0),
            dict(max_results=1001),
            dict(keyword="x" * 201),
            dict(location="x" * 101),
        ):
            with self.assertRaises(ValueError, msg=str(bad)):
                q.build_payload(self.args(**bad))

    def test_cost_cap(self):
        one = lambda n: {"searchUrls": [], "maxResults": n}
        self.assertEqual(q.cost_cap(one(1), None), 0.00305)
        self.assertEqual(q.cost_cap(one(3), None), 0.00905)
        self.assertEqual(q.cost_cap(one(5), None), 0.01505)
        self.assertEqual(q.cost_cap(one(10), None), 0.03005)
        self.assertEqual(q.cost_cap(one(50), None), 0.15005)
        self.assertEqual(q.cost_cap(one(100), None), 0.30005)
        self.assertEqual(q.cost_cap(one(1000), None), 3.00005)
        two = {"searchUrls": ["https://builtin.com/jobs/a", "https://builtin.com/jobs/b"], "maxResults": 3}
        self.assertEqual(q.cost_cap(two, None), 0.01805)
        self.assertEqual(q.cost_cap(one(10), 0.05), 0.05)
        with self.assertRaises(ValueError):
            q.cost_cap(one(10), 0)
        with self.assertRaises(ValueError):
            q.cost_cap(one(10), -1)

    def test_dry_run_cli(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--keyword", "python",
             "--max-results", "5", "--dry-run"],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(proc.stdout)
        self.assertTrue(out["dry_run"])
        self.assertEqual(out["body"], {
            "searchUrls": [],
            "keyword": "python",
            "location": "",
            "remoteOnly": False,
            "maxResults": 5,
        })
        self.assertEqual(out["effective_searches"], 1)
        self.assertEqual(out["max_total_charge_usd"], 0.01505)
        self.assertEqual(out["estimated_cost_usd"], 0.01505)
        self.assertNotIn("APIFY_TOKEN=", proc.stdout)
        self.assertIn("0.003", out["note"])

        proc = subprocess.run(
            [sys.executable, str(SCRIPT),
             "--search-url", "https://builtin.com/jobs/dev-engineering/python",
             "--search-url", "https://builtin.com/jobs/remote?search=python",
             "--keyword", "senior", "--location", "Chicago", "--remote-only",
             "--max-results", "3", "--contains", "engineer",
             "--job-id", "13921321", "--filter-company", "Cloudflare",
             "--location-contains", "United", "--work-type", "Remote",
             "--seniority", "Senior level", "--min-salary", "100000",
             "--max-salary", "250000", "--exclude-no-results",
             "--sort", "salary", "--dry-run"],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(proc.stdout)
        self.assertEqual(out["body"], {
            "searchUrls": [
                "https://builtin.com/jobs/dev-engineering/python",
                "https://builtin.com/jobs/remote?search=python",
            ],
            "keyword": "senior",
            "location": "Chicago",
            "remoteOnly": True,
            "maxResults": 3,
        })
        self.assertEqual(out["effective_searches"], 2)
        self.assertEqual(out["max_total_charge_usd"], 0.01805)
        self.assertEqual(out["local_filters"], {
            "contains": "engineer",
            "job_id": "13921321",
            "filter_company": "Cloudflare",
            "location_contains": "United",
            "work_type": "Remote",
            "seniority": "Senior level",
            "min_salary": 100000,
            "max_salary": 250000,
            "exclude_no_results": True,
            "sort": "salary",
        })

    def test_invalid_options_cli(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--keyword", "python",
             "--max-results", "1001", "--dry-run"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("between 1 and 1000", proc.stderr)

        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--search-url", "https://example.com/jobs",
             "--dry-run"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("--search-url", proc.stderr)

        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--keyword", "python",
             "--work-type", "Freelance", "--dry-run"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)

    def test_missing_token_exits_2(self):
        env = {k: v for k, v in os.environ.items() if k != "APIFY_TOKEN"}
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--keyword", "python", "--max-results", "1"],
            capture_output=True, text=True, env=env,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("APIFY_TOKEN", proc.stderr)

    def test_local_filters(self):
        rows = [
            {"job_id": "13921321", "title": "Senior Customer Engineer",
             "company": "Cloudflare", "location": "United States",
             "work_type": "Remote", "is_remote": True, "seniority": "Senior level",
             "salary_min": None, "salary_max": None, "salary_currency": None},
            {"job_id": "13677824", "title": "Lead Physical AI Engineer",
             "company": "Caterpillar", "location": "Irving, TX, USA",
             "work_type": "Hybrid", "is_remote": False, "seniority": "Senior level",
             "salary_min": 128000, "salary_max": 209000, "salary_currency": "USD"},
            {"job_id": "13921303", "title": "Senior Simulation Engineer",
             "company": "Caterpillar", "location": "Irving, TX, USA",
             "work_type": "Hybrid", "is_remote": False, "seniority": None,
             "salary_min": 113000, "salary_max": 183000, "salary_currency": "USD"},
            {"job_id": "13921136", "title": "Research Staff",
             "company": "Deepgram", "location": "2 Locations",
             "work_type": "Remote", "is_remote": True, "seniority": None,
             "salary_min": 149000, "salary_max": 338000, "salary_currency": "USD"},
            {"status": "no_results",
             "message": "The run finished and found no results for this input."},
        ]
        ids = lambda result: [r.get("job_id") for r in result]
        self.assertEqual(ids(q.local_filters(rows, contains="cloudflare")), ["13921321"])
        self.assertEqual(ids(q.local_filters(rows, contains="engineer")),
                         ["13921321", "13677824", "13921303"])
        self.assertEqual(ids(q.local_filters(rows, job_id="13921303")), ["13921303"])
        self.assertEqual(ids(q.local_filters(rows, filter_company="caterpillar")),
                         ["13677824", "13921303"])
        self.assertEqual(ids(q.local_filters(rows, location_contains="IRVING")),
                         ["13677824", "13921303"])
        self.assertEqual(ids(q.local_filters(rows, work_type="Remote")),
                         ["13921321", "13921136"])
        self.assertEqual(ids(q.local_filters(rows, seniority="Senior level")),
                         ["13921321", "13677824"])
        self.assertEqual(ids(q.local_filters(rows, min_salary=200000)),
                         ["13677824", "13921136"])
        self.assertEqual(ids(q.local_filters(rows, max_salary=150000)),
                         ["13677824", "13921303", "13921136"])
        self.assertEqual(ids(q.local_filters(rows, min_salary=100000, max_salary=190000)),
                         ["13677824", "13921303", "13921136"])
        self.assertEqual(ids(q.local_filters(rows, exclude_no_results=True)),
                         ["13921321", "13677824", "13921303", "13921136"])
        self.assertEqual(
            ids(q.local_filters(rows, exclude_no_results=True, sort="title")),
            ["13677824", "13921136", "13921321", "13921303"],
        )
        self.assertEqual(
            ids(q.local_filters(rows, exclude_no_results=True, sort="company")),
            ["13677824", "13921303", "13921321", "13921136"],
        )
        self.assertEqual(
            ids(q.local_filters(rows, exclude_no_results=True, sort="location")),
            ["13921136", "13677824", "13921303", "13921321"],
        )
        self.assertEqual(
            ids(q.local_filters(rows, exclude_no_results=True, sort="salary")),
            ["13921136", "13677824", "13921303", "13921321"],
        )
        self.assertEqual(q.local_filters(rows, contains="no-such-text"), [])
        sentinel_only = q.local_filters(rows, exclude_no_results=False)
        self.assertEqual(sentinel_only[-1].get("status"), "no_results")


class BundleTests(unittest.TestCase):
    def test_snapshot_contract(self):
        snap = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snap["actor"], "benthepythondev/builtin-jobs-scraper")
        self.assertEqual(snap["store_url"], ACTOR_URL)
        self.assertEqual(snap["actor_id"], "t3q7x399FjpXQj0uD")
        self.assertEqual(snap["name"], "builtin-jobs-scraper")
        self.assertEqual(snap["mcp_url"], MCP_URL)
        self.assertEqual(snap["pricing_model"], "PAY_PER_EVENT")
        self.assertEqual(
            [event["price_usd"] for event in snap["pricing_events"]],
            [5e-05, 0.003],
        )
        self.assertEqual(snap["pricing_events"][1]["tiers_usd"]["BRONZE"], 0.0027)
        self.assertEqual(snap["pricing_events"][1]["tiers_usd"]["GOLD"], 0.0024)
        self.assertTrue(snap["pricing_effective_since"].startswith("2026-08-02"))
        self.assertIn("BuiltIn Jobs Scraper", snap["title"])
        self.assertIn("JOBS", snap["categories"])

    def test_effective_pricing_picks_latest_started_entry(self):
        infos = [
            {"pricingModel": "PAY_PER_EVENT", "startedAt": "2026-07-02T22:31:50.125Z",
             "pricingPerEvent": {"actorChargeEvents": {
                 "apify-actor-start": {"eventPriceUsd": 5e-05},
                 "apify-default-dataset-item": {"eventPriceUsd": 0.003},
             }}},
            {"pricingModel": "PAY_PER_EVENT", "startedAt": "2026-08-02T09:42:00.000Z",
             "pricingPerEvent": {"actorChargeEvents": {
                 "apify-actor-start": {"eventTieredPricingUsd": {
                     "FREE": {"tieredEventPriceUsd": 5e-05},
                     "GOLD": {"tieredEventPriceUsd": 4e-05}}},
                 "apify-default-dataset-item": {"eventTieredPricingUsd": {
                     "FREE": {"tieredEventPriceUsd": 0.003},
                     "GOLD": {"tieredEventPriceUsd": 0.0024}}},
             }}},
            {"pricingModel": "PAY_PER_EVENT", "startedAt": "2099-01-01T00:00:00.000Z",
             "pricingPerEvent": {"actorChargeEvents": {
                 "apify-default-dataset-item": {"eventPriceUsd": 0.5}}}},
        ]
        info = gs.effective_pricing_info(infos)
        self.assertEqual(info["startedAt"], "2026-08-02T09:42:00.000Z")
        ev = info["pricingPerEvent"]["actorChargeEvents"]["apify-default-dataset-item"]
        self.assertEqual(gs.event_price(ev), 0.003)
        self.assertEqual(gs.event_tiers(ev)["GOLD"], 0.0024)
        self.assertIsNone(gs.effective_pricing_info([]))

    def test_sample_output(self):
        rows = json.loads(
            (SKILL_DIR / "examples" / "real-sample-output.json").read_text(encoding="utf-8")
        )
        self.assertEqual(len(rows), 3)
        for row in rows:
            self.assertEqual(set(row), BASE_FIELDS)
            self.assertTrue(row["url"].startswith("https://builtin.com/job/"))
            self.assertTrue(row["company_url"].startswith("https://builtin.com/company/"))
            self.assertEqual(row["search"], "https://builtin.com/jobs?search=python")
            self.assertIsInstance(row["is_remote"], bool)
            self.assertEqual(row["is_remote"], row["work_type"] == "Remote")
            self.assertIsInstance(row["salary_min"], (int, type(None)))
        self.assertEqual(rows[0]["job_id"], "13921321")
        self.assertEqual(rows[0]["company"], "Cloudflare")
        self.assertEqual(rows[0]["work_type"], "Remote")
        self.assertTrue(rows[0]["is_remote"])
        self.assertIsNone(rows[0]["salary_min"])
        self.assertIsNone(rows[0]["salary_currency"])
        self.assertEqual(rows[1]["job_id"], "13677824")
        self.assertEqual(rows[1]["salary_min"], 128000)
        self.assertEqual(rows[1]["salary_max"], 209000)
        self.assertEqual(rows[1]["salary_currency"], "USD")
        self.assertEqual(rows[1]["location"], "Irving, TX, USA")
        self.assertEqual(rows[2]["salary_max"], 183000)

    def test_input_example(self):
        inp = json.loads(
            (SKILL_DIR / "examples" / "input-python.json").read_text(encoding="utf-8")
        )
        self.assertEqual(inp, {
            "keyword": "python",
            "maxResults": 3,
            "remoteOnly": False,
        })

    def test_docs_install_and_links(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        for text in (readme, llms):
            self.assertIn(
                "npx skills add benthepythondev00/builtin-jobs-scraper-skill", text
            )
            self.assertIn(ACTOR_URL, text)
            self.assertIn(MCP_URL, text)

    def test_no_prohibited_links_in_bundle(self):
        for path in ROOT.rglob("*"):
            if not path.is_file() or "tests" in path.parts or path.suffix == ".pyc":
                continue
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            for needle in PROHIBITED:
                self.assertNotIn(needle, text, f"{needle} in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
