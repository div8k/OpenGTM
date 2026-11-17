# Creator shortlist columns

`creator-shortlist.csv` is the import format for `open-gtm creators import` and a
plain spreadsheet template when working by hand. Leave a cell empty when unknown.
Never fill a cell with a guess.

| Column | Meaning |
| --- | --- |
| id | Your own stable ID for the creator |
| name, handles, profile_urls | As shown publicly; several values separated by `;` |
| public_business_contact_source | Where a business contact is publicly listed (URL); not a guessed address |
| niche, formats | Free text; `;` separated |
| creator_location, creator_location_source | Where they live or film, and the evidence |
| location_claims | Other locations claimed elsewhere (`;` separated); a mismatch is flagged as a conflict |
| audience_geography | `Place:share` pairs, e.g. `Brampton:0.35;Toronto:0.30` |
| audience_data_source | Media kit, analytics export, marketplace data. Empty means audience is unknown |
| languages_evidenced | Languages seen in their content |
| portfolio_urls | Direct links you opened |
| sampled_content_count, recent_views | Recent sample; views `;` separated. The median is used, not the maximum |
| metrics_observed_at | Date you looked (YYYY-MM-DD) |
| sponsored_examples | Links to sponsored work |
| rate, currency, rate_date | Published or quoted only |
| rights_organic, rights_paid | `yes`, `no`, or empty for unknown |
| travel_ok, remote_only | `yes`, `no`, or empty |
| available_by | Earliest delivery date (YYYY-MM-DD) |
| conflicts | Explicit conflicts, e.g. competitor exclusivity |
| rating_* | 0–1, only where you have evidence; empty otherwise |
| risks, missing_information, next_step | Free text |
