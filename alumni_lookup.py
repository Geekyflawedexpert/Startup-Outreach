"""Build a LinkedIn research queue. Optionally discover profiles with Brave Search.
Usage: python3 alumni_lookup.py companies.csv data/alumni.csv [--discover]
Optional: --contacts reviewed.csv with company, name, profile_url, work_email,
work_phone, contact_source, and graduation_year columns. Use one row per person. An optional work_contact_text
column accepts the business contact lines copied from a profile or professional page.
"""
import argparse
import csv
import json
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

FIELDS = ["company", "job", "hiring_status", "name", "profile_url", "school_and_employment",
          "graduation_year", "linkedin_people_search", "work_email", "work_phone", "contact_source"]
SCHOOL = "Indian Institute of Technology Bombay"

def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))

def profile(url):
    parts = urlsplit(url)
    host = parts.hostname or ""
    return parts.scheme == "https" and (host == "linkedin.com" or host.endswith(".linkedin.com")) and parts.path.startswith("/in/")

def discover(company, key):
    query = f'site:linkedin.com/in/ "{company}" ("IIT Bombay" OR "Indian Institute of Technology, Bombay")'
    url = "https://api.search.brave.com/res/v1/web/search?" + urlencode({"q": query, "count": 5})
    request = Request(url, headers={"X-Subscription-Token": key, "Accept": "application/json"})
    with urlopen(request, timeout=20) as response:
        results = json.load(response).get("web", {}).get("results", [])
    return [(item["title"].split(" - ")[0].split(" | ")[0], item["url"])
            for item in results if profile(item.get("url", ""))]

def extract_shared_details(row):
    """Import unambiguous details from manually selected work-contact lines."""
    snippet = row.get("work_contact_text", "")
    emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", snippet))
    phones = set()
    for line in snippet.splitlines():
        if re.search(r"\b(phone|mobile|tel|office|call|work)\b", line, re.I):
            for value in re.findall(r"(?<!\w)\+?\d[\d ()-]{6,}\d", line):
                if 7 <= sum(c.isdigit() for c in value) <= 15:
                    phones.add(value.strip())
    for field, values in (("work_email", emails), ("work_phone", phones)):
        if not row.get(field) and len(values) == 1:
            row[field] = values.pop()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("companies", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--contacts", type=Path)
    parser.add_argument("--discover", action="store_true")
    args = parser.parse_args()
    if args.output.resolve() in {p.resolve() for p in (args.companies, args.contacts) if p}:
        parser.error("Output must be separate from the inputs.")
    key = os.getenv("BRAVE_SEARCH_API_KEY")
    if args.discover and not key:
        parser.error("--discover requires BRAVE_SEARCH_API_KEY")
    contacts = {}
    for row in read_rows(args.contacts) if args.contacts else []:
        if not row.get("company") or not profile(row.get("profile_url", "")):
            parser.error("Each reviewed contact needs a company and a LinkedIn profile URL.")
        extract_shared_details(row)
        if (row.get("work_email") or row.get("work_phone")) and not re.match(r"https?://", row.get("contact_source", "")):
            parser.error("Include the source URL for each shared work email or phone.")
        contacts.setdefault(row["company"].strip().casefold(), []).append(row)
    rows = []
    for item in read_rows(args.companies):
        company = (item.get("Company") or item.get("company") or "").strip()
        if not company:
            parser.error("Missing Company or company column/value.")
        people = list(contacts.get(company.casefold(), []))
        name = item.get("IIT Bombay contact lead", "")
        if name:
            people.append({"name": name, "profile_url": item.get("Public profile or bio URL", "")})
        if args.discover:
            for candidate, link in discover(company, key):
                people.append({"name": candidate, "profile_url": link})
        seen = set()
        for person in people or [{}]:
            link = person.get("profile_url", "")
            identity = urlsplit(link).path.rstrip("/").lower() if profile(link) else link
            if identity in seen:
                continue
            seen.add(identity)
            search = "https://www.linkedin.com/search/results/people/?" + urlencode({"keywords": f'"{company}" "{SCHOOL}"'})
            rows.append(dict(company=company, job=item.get("Listed role") or item.get("job_title", ""),
                hiring_status=item.get("hiring_status") or "Needs live opening check",
                linkedin_people_search=search, school_and_employment="Check current employer, education and batch",
                **{k: person.get(k, "") for k in ("name","profile_url","graduation_year","work_email","work_phone","contact_source")}))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8-sig", newline="", dir=args.output.parent, delete=False) as out:
        writer = csv.DictWriter(out, FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(out.name, args.output)
    print(f"Wrote {len(rows)} rows to {args.output}")

if __name__ == "__main__":
    main()
