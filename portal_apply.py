"""Fill a reviewed application with Playwright and keep a private submission ledger.

Install: pip install playwright && playwright install chromium
Run: python portal_apply.py data/application.json [--submit]
JSON keys: company, job_id, application_url, fields (exact label to text),
resume_path, resume_label. Optional: selections (label to option label).
For submission supply submit_button (exact accessible name) and receipt_text
(exact confirmation text for that portal). Only use a reviewed live form.
"""
import argparse
import json
import sqlite3
from pathlib import Path
from urllib.parse import urlparse

def main():
    from playwright.sync_api import sync_playwright
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    parser.add_argument("--submit", action="store_true")
    args = parser.parse_args()
    packet = json.loads(args.packet.read_text())
    url = packet["application_url"]
    if urlparse(url).scheme != "https":
        parser.error("Use the employer's HTTPS application URL.")
    resume = Path(packet["resume_path"]).expanduser().resolve(strict=True)
    key = (packet["company"].strip().casefold(), str(packet["job_id"]).strip())
    if not all(key):
        parser.error("Provide a company and requisition ID.")
    if args.submit and not all(packet.get(k) for k in ("submit_button","receipt_text")):
        parser.error("Submission needs the portal's button name and receipt text.")
    data = Path("data")
    data.mkdir(exist_ok=True)
    with sqlite3.connect(data / "applications.db") as db, sync_playwright() as pw:
        db.execute("CREATE TABLE IF NOT EXISTS submissions(company TEXT, job TEXT, status TEXT, PRIMARY KEY(company, job))")
        if db.execute("SELECT status FROM submissions WHERE company=? AND job=?", key).fetchone():
            parser.error("This job already has a submission attempt. Check the portal receipt.")
        browser = pw.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto(url)
        for label, value in packet.get("fields", {}).items():
            page.get_by_label(label, exact=True).fill(value)
        for label, value in packet.get("selections", {}).items():
            page.get_by_label(label, exact=True).select_option(label=value)
        page.get_by_label(packet["resume_label"], exact=True).set_input_files(str(resume))
        if args.submit:
            receipt = page.get_by_text(packet["receipt_text"], exact=True)
            if receipt.is_visible():
                parser.error("Receipt is visible before submission. Check the application URL.")
            db.execute("INSERT INTO submissions VALUES (?, ?, 'attempted')", key)
            db.commit()
            page.get_by_role("button", name=packet["submit_button"], exact=True).click()
            receipt.wait_for(state="visible")
            db.execute("UPDATE submissions SET status='confirmed' WHERE company=? AND job=?", key)
            print("Portal confirmation received.")
        else:
            input("Form filled for inspection. Press Enter to close the preview.")
        browser.close()

if __name__ == "__main__":
    main()
