# Pilot batch report — 2026-11-17

First end-to-end run of the research pipeline against live public pages.
Input: `2026-11-17-pilot.txt` (12 URLs from the blueprint's seed register).

## What happened

| Step | Result |
| --- | --- |
| Discovered | 12 URLs, 12 unique |
| Run 1 | 12 × `retry_later`: Python on the build machine had no trusted certificate bundle (`CERTIFICATE_VERIFY_FAILED`). Error message and docs improved as a result |
| Run 2 (`--resume`, `SSL_CERT_FILE=/etc/ssl/cert.pem`) | 12 fetched with meaningful content, 24 requests, no duplicates, no login walls, no instruction-like text flagged |
| Reviewed | 4 documents read in full by an agent reviewer (`claude-opus-5-5`, rubric-1) |
| Accepted | 3 |
| Rejected by review | 1 (Gong CTA study: mean score 2.86 < 3.0) |
| Pending review | 8 |

Tool profiles: 1 (Modash, documentation-reviewed). Actionable playbooks: 0 — none
of the four reviewed pages states a goal, steps, metric, and stop rule together.

These reviews are agent reviews. No human has reviewed them.

## Reviewed documents (original summaries, CC BY 4.0)

| Document | Decision | Summary |
| --- | --- | --- |
| [Dropbox: How to refer friends](https://help.dropbox.com/storage-space/earn-space-referring-friends) | accepted | Rewards are credited only after the invited person signs up through the link, installs and logs in to the desktop app, and verifies their email. Current programme only; says nothing about historical growth. |
| [Google: Tips to improve your local ranking](https://support.google.com/business/answer/7091) | accepted | Verify, keep details complete, reply to reviews, add photos. Results depend mainly on relevance, distance, and prominence (also called popularity). Ranking cannot be bought. |
| [Modash: Find the perfect match](https://help.modash.io/en/articles/5688853-find-the-perfect-match-using-search-filters) | accepted | Separate creator-location and audience-location filters; an audience-location match can still leave many followers elsewhere. Vendor claims about database size are unverified. |
| [Gong: Cold email CTA](https://www.gong.io/blog/this-surprising-cold-email-cta-will-help-you-book-a-lot-more-meetings) | rejected | 304,174 customer emails (2020). Interest asks did best cold; specific-time asks did best in active deals. Too little method and data to accept; kept as a hypothesis. |

## Changes made because of this batch

- `evidence.md` and `local.md`: Google's wording (prominence / popularity; no paid
  ranking), Gong's sample and date, Modash's caveat on audience-location matches.
- `data/seed/claims.json`: denominators and dates added to two claims.
- Fetcher: clearer certificate error; docs: troubleshooting section.
- Coverage report: new "pending review" count.

## Remaining

Review the 8 pending documents (Bessemer, April Dunford, YC/Segment, Shopify ×2,
Decibel/Notion, Reforge, First Round). See `research/BACKLOG.md`.
