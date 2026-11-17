# Source plan

Working collection plan. Category slots add up to 6,000 before overlap and
exclusions; the global unique-source count is computed separately by
`open-gtm research coverage`.

| Category | Slots | Main routes | Notes |
| --- | ---: | --- | --- |
| Tool profiles | 1,000 | Official vendor pages, pricing pages, documentation; landscape directories for discovery only | One profile per product. Verify at the vendor. Pricing has a check date |
| Playbooks | 3,000 | First Round Review, YC, Bessemer, Gong Labs, Clay University, lemlist playbooks, HubSpot resources, Shopify, Reforge public articles, Demand Curve public material, operator interviews | Must be followable: goal, steps, metric, stop rule |
| Public social posts | 1,500 | Public permalinks, permitted platform interfaces, user-provided exports | Metadata and original analysis only. Include ordinary and unsuccessful posts |
| Case studies | 250 | Company blogs, investor interviews, platform case studies | Mark self-reported and vendor-published claims |
| Official / research references | 250 | Platform documentation, help centers, published research | Recheck before release |

## Stratification

Business type (B2B software, consumer app, local, ecommerce, services, open source,
creator-led) × motion (founder-led sales, outbound, content, creators/UGC, local,
community, referral, product-led) × geography × stage.

## Query patterns (examples)

- `"founder-led sales" playbook site:<publisher>`
- `local bakery marketing case study`
- `<tool category> pricing` (then open the vendor's own page)
- `UGC brief template <niche>`

## Access rules

- Use sitemaps and RSS where the publisher allows; respect `robots.txt`.
- Gated content goes to the blocked queue unless the user supplies licensed access
  or text. Never evade access controls.
- Directories are for discovery only.

## Budget

No paid provider is required. Use `--max-requests`, `--max-sources`, and
`--max-runtime` on every run. Report actual counts after each batch.
