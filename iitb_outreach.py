"""Private referral workflow. Run python3 iitb_outreach.py --help.
lookup reads an alumni_lookup CSV and prints one reviewed work address on success.
check logs in and opens the drafts mailbox read-only. draft saves an RFC822
message prepared locally by the applicant (including any resume attachment).
Secrets are entered at hidden prompts or provided by the environment.
"""
import argparse
import csv
import getpass
import hashlib
import imaplib
import json
import os
import re
import ssl
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

def secret(key):
    return os.environ.get(key) or getpass.getpass(key + ": ")

def lookup(args):
    with args.queue.open(encoding="utf-8-sig", newline="") as source:
        matches = [r for r in csv.DictReader(source) if r["company"].casefold() == args.company.casefold()
                   and r["name"].casefold() == args.name.casefold()]
    if len(matches) != 1:
        raise ValueError("Select one named contact from the alumni queue.")
    link = matches[0]["profile_url"]
    parts = urlsplit(link)
    if not re.fullmatch(r"(?:[a-z]+\.)?linkedin\.com", parts.hostname or "") or not parts.path.startswith("/in/"):
        raise ValueError("A LinkedIn member profile is needed.")
    req = Request("https://api.apollo.io/api/v1/people/match",
                  data=json.dumps({"linkedin_url":link}).encode(),
                  headers={"Content-Type":"application/json","X-Api-Key":secret("APOLLO_API_KEY")})
    with urlopen(req, timeout=25) as resp:
        person = json.load(resp).get("person") or {}
    address = person.get("email") or ""
    if (person.get("email_status") != "verified" or
        address.rpartition("@")[2].lower() != args.domain.lower() or
        urlsplit(person.get("linkedin_url") or "").path.rstrip("/") != parts.path.rstrip("/")):
        raise ValueError("No verified work address matching the requested domain and profile.")
    print(address)

def prepare(path, sender):
    raw = path.read_bytes()
    msg = BytesParser(policy=policy.SMTP).parsebytes(raw)
    if parseaddr(str(msg.get("From","")))[1].casefold() != sender.casefold():
        raise ValueError("Draft From address must match --email.")
    if not msg.get("To") or not msg.get("Subject"):
        raise ValueError("Draft needs To and Subject headers.")
    if msg.get("Message-ID"):
        del msg["Message-ID"]
    identifier = "<" + hashlib.sha256(raw).hexdigest() + "@iitb.ac.in>"
    msg["Message-ID"] = identifier
    return identifier, msg.as_bytes(policy=policy.SMTP)

def mailbox(args):
    payload = prepare(args.message, args.email) if args.action == "draft" else None
    with imaplib.IMAP4_SSL("imap.iitb.ac.in",993,ssl_context=ssl.create_default_context(),timeout=25) as client:
        client.login(args.login, secret("IITB_IMAP_TOKEN"))
        folder = args.folder
        if not folder:
            status, lines = client.list()
            for line in lines if status == "OK" else []:
                m = re.match(rb'^\(([^)]*)\)\s+(?:"[^"]*"|NIL)\s+(.+)$', line or b"")
                if m and b"\\drafts" in m[1].lower().split():
                    folder = m[2].decode("ascii")
                    break
        folder = folder or "Drafts"
        if client.select(folder,readonly=True)[0] != "OK":
            raise ValueError("Could not open Drafts. Supply the actual IMAP mailbox name with --folder.")
        if payload:
            message_id, data = payload
            status, found = client.search(None,"HEADER","Message-ID",message_id)
            if status != "OK":
                raise RuntimeError("Draft lookup failed.")
            if found[0]:
                print("This draft already exists.")
                return
            if client.append(folder,r"(\Draft)",None,data)[0] != "OK":
                raise RuntimeError("Draft append failed.")
            print("Draft saved.")
        else:
            print("Authenticated successfully. Drafts mailbox is accessible.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action",required=True)
    p = actions.add_parser("lookup",help="One Apollo lookup; may consume credits")
    p.add_argument("queue",type=Path)
    for field in ("company","name","domain"):
        p.add_argument("--"+field,required=True)
    for action in ("check","draft"):
        p = actions.add_parser(action)
        p.add_argument("--login",required=True,help="IITB mail client username")
        p.add_argument("--folder")
        if action == "draft":
            p.add_argument("--email",required=True)
            p.add_argument("message",type=Path)
    args = parser.parse_args()
    if args.action == "lookup":
        lookup(args)
    else:
        mailbox(args)

if __name__ == "__main__":
    main()
