# Startup outreach

A local-first job search pipeline for recently funded startups. Python 3.9+.

| Milestone | Deliverable | Status |
|---|---|---|
| 1. Company intake | Import a recent-funding Tracxn CSV, deduplicate by domain, preserve saved research | Implemented |
| 2. Job discovery | Generate search links, then collect and verify active roles with source and date | Search links implemented |
| 3. Résumé matching | Score titles and descriptions across four tracks, then map to actual PDFs and check eligibility | Standalone keyword matcher implemented |
| 4. Contact discovery | Prefer a relevant IIT Bombay alum, record profile evidence, enrich verified work email | Alumni search links implemented |
| 5. Outreach | Prepare Gmail drafts with the selected PDF and review before sending | Planned |
| 6. Tracking | Record applications, draft IDs, replies, deduplication and follow-ups | Planned |

## Run locally

Place private inputs and generated output under data/ (ignored by Git).

    mkdir -p data
    python3 startup_search.py data/companies.csv data/queue.csv
    python3 match_role.py "Associate Product Manager" "Own the product roadmap"

Filter by funding date in Tracxn before exporting. CSV headers Company Name and Website are supported. Re-imports append unseen domains. Search links require manual review. The matcher returns tied tracks for review and leaves unrecognized roles unassigned. Neither script contacts anyone.

## Next implementation

Use the first export to verify header aliases. Add a separate jobs table keyed by company domain and job URL to handle multiple openings. Record posted and speculative outreach separately. Connect the jobs table to the matcher and a private track-to-PDF configuration before adding Apollo and Gmail.
