"""Build an editable startup research queue from a Tracxn CSV.
Run: python3 startup_search.py companies.csv queue.csv
Re-run with the same queue to append new companies and preserve research.
Use a recent-funding filter in Tracxn before exporting.
"""
import argparse
import csv
import os
import tempfile
from pathlib import Path
from urllib.parse import urlencode, urlsplit

FIELDS = ["company", "domain", "funding_date", "role_search", "alumni_search",
          "job_title", "job_url", "resume_track", "contact", "alumni_evidence",
          "work_email", "email_status", "status"]

def pick(row, *names):
    return next((row[key] for key in names if row.get(key)), "")

def search(query):
    return "https://www.google.com/search?" + urlencode({"q": query})

def build(source, destination):
    if source.resolve() == destination.resolve():
        raise ValueError("Choose a separate queue file.")
    rows = []
    if destination.exists():
        with destination.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames != FIELDS:
                raise ValueError("Existing queue has a different header.")
            rows.extend(reader)
    seen = {row["domain"] for row in rows}
    added = skipped = 0
    with source.open(encoding="utf-8-sig", newline="") as handle:
        for raw in csv.DictReader(handle):
            row = {k.strip().lower(): (v or "").strip() for k, v in raw.items() if k}
            company = pick(row, "company", "company name", "name")
            site = pick(row, "website", "company website", "domain", "website url")
            host = urlsplit(site if "://" in site else "//" + site).hostname or ""
            host = host.lower().removeprefix("www.")
            if not company or "." not in host or " " in host:
                skipped += 1
                continue
            if host in seen:
                continue
            seen.add(host)
            rows.append(dict(company=company, domain=host,
                funding_date=pick(row, "funding date", "last funding date", "latest funding date"),
                role_search=search(f'"{company}" (careers OR hiring OR jobs)'),
                alumni_search=search(f'site:linkedin.com/in "{company}" ("IIT Bombay" OR "Indian Institute of Technology Bombay")'),
                status="Research"))
            added += 1
    if skipped and not rows:
        raise ValueError("No usable rows. Check company and website column headers.")
    with tempfile.NamedTemporaryFile(mode="w", dir=destination.parent, encoding="utf-8-sig",
                                     newline="", delete=False) as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(handle.name, destination)
    print(f"{added} added, {skipped} missing usable company or domain, {len(rows)} in queue.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    build(args.source, args.destination)
