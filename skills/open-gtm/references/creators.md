# Creator discovery, verification, and matching

## Contract

- **Inputs:** objective (asset production, audience distribution, or hybrid), the
  creator brief intake below, geography and budget from the business brief.
- **Output:** a shortlist in the `assets/creator-shortlist.csv` fields, each with
  a fit score, evidence coverage, a plain-language rationale, risks, and next step.
- **Missing-information fallback:** no browsing or marketplace access → deliver the
  search brief (queries, where to look, what to check), a blank shortlist template,
  and screening criteria. Do not list people you did not verify.
- **Applies to:** local, consumer, ecommerce, and software with a demonstrable
  product.
- **Evidence:** every recommended creator has direct profile links you opened, an
  evidence date, and a recent-content sample. Unknown stays unknown.
- **Boundaries:** discovery and drafting only. Contact follows `creator-outreach.md`
  and the saved authorization.

## Intake

Collect what the objective needs; skip the rest:

niche and subniche; product familiarity; target city or region; required filming
location; audience geography; travel radius; content language; format; number of
deliverables; timeline; per-creator and total budget with currency; product
shipment or visit needs; organic use; paid use; usage duration; raw footage;
editing rights; exclusivity; brand approval; whether the creator must publish.

Do not ask for or infer personal attributes that the work does not require. A
language requirement is about the content and the audience, not an assumed identity.
Never infer sensitive characteristics from names or photos.

## Two different questions

- **Where does the creator live or film?** Matters for on-site production.
- **Where does their audience live?** Matters for distribution.

These are independent. A creator who lives nearby can have an overseas audience;
they may be an excellent producer and a poor distributor for a local shop. A
geotag does not prove residence. Residence does not prove audience location.
Record each with its own evidence, and score production fit and distribution fit
separately.

## Where to look

Use what is actually available, and verify a tool's capability and the user's
account access before relying on it:

- Official marketplaces: TikTok One, Instagram's creator marketplace (eligibility
  and access vary by account and region).
- Creator platforms: Collabstr (niche, city or region, platform, price filters),
  Modash (separate creator-location and audience-location filters; paid).
- Public search, public portfolios, local publication contributor pages, community
  event participants, and lists the user provides.

No paid platform is required. The manual path is: public search → open profiles →
check recent content → ask for a media kit.

Query patterns (examples of queries, not creator recommendations):

- `<city> <niche> UGC creator portfolio`
- `<neighbourhood or nearby city> <niche> creator Instagram`
- `<product category> demo creator portfolio`
- `site:collabstr.com <city> <niche>`

Build variations from niche synonyms, city and neighbourhood names, service-area
terms, platform, and format.

## Verify

- Aim for about 20 candidates when access and budget allow; verify enough to return
  five to ten useful matches. If only three qualify, return three and explain the
  coverage gap. **Never pad the table with invented people.**
- Open each recommended profile. Inspect accessible recent content, not just a
  pinned or viral clip. Record the evidence date and direct links.
- For typical reach, use the median of a recent sample and state the sample size.
  Flag a single outlier instead of ranking on it.
- Deduplicate across platforms only through corroborating links between profiles,
  not similar names.
- If audience geography is not available, mark it unknown and request a media kit
  or an authorized analytics export.
- If sources disagree (bio says one city, portfolio says another), show both and
  flag the conflict. Do not silently choose.
- Do not fabricate contact details. Record only a publicly listed business contact
  and where it was listed.
- Mark prices unknown unless published or quoted; record currency and date. A
  marketplace package price may exclude posting, ad rights, travel, editing, or
  exclusivity.

## Shortlist fields

creator name; handles; profile links; public business contact source; niche;
content formats; creator location and evidence; audience location and evidence;
languages evidenced; recent activity; portfolio examples; sample size; typical
views if observable; engagement denominator; sponsored-content examples; rates;
currency; rate date; usage-rights status; travel needs; fit rationale; risks;
missing information; suggested next step.

Keep real creator data in the user's private workspace.

## Matching

Default weights. These are product decisions, adjustable per campaign, not
empirical laws.

| Dimension | Asset production | Audience distribution |
| --- | ---: | ---: |
| Niche and product understanding | 25 | 20 |
| Portfolio / creative fit | 25 | 15 |
| Production logistics / local filming fit | 20 | 5 |
| Audience relevance and target geography | 0 | 30 |
| Relevant performance / reliability evidence | 10 | 15 |
| Budget and rights fit | 20 | 15 |
| Total | 100 | 100 |

For a hybrid, score both columns and report both.

**Hard gates first.** A creator who fails a gate is not ranked:

- Required geography for on-site filming (a remote-only creator fails).
- Deadline cannot be met.
- Required rights unavailable.
- An explicit conflict (for example a current exclusive with a competitor).
- Rate clearly beyond the budget in the same currency.

An unknown is not a pass. An unverified gate makes the result **provisional**.

**Scoring.** Rate each dimension from 0 to 1 only where there is evidence;
otherwise leave it unknown. Then report:

- **Fit range:** the low end counts unknown dimensions as 0, the high end as full
  marks. With complete evidence the two are equal.
- **Evidence coverage:** the share of the weights backed by evidence.

Do not renormalize the weights to hide missing audience evidence, and do not
present a confident "top match" from a wide range. Avoid false precision: report
whole numbers.

**Rights.** If paid-usage rights are unknown, the creator is "not ready for paid
amplification", whatever the score.

**Explain.** Each recommendation gets two or three plain sentences: why they fit,
what is unverified, what to ask next.

If the `open-gtm` CLI is available, `open-gtm creators rank` applies exactly these
rules; otherwise apply them by hand.

## Pipeline

Statuses and transitions are in `creator-outreach.md`.
