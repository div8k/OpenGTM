# Measurement and review

## Contract

- **Inputs:** results the user provides (posts and their numbers, visits,
  inquiries, bookings, orders, activation, retention, spend), the experiments on
  record, the period.
- **Output:** a review answering four questions: what happened, what can we infer,
  what remains unknown, what should change. Each experiment gets a decision:
  stop, continue, or change. Use `assets/weekly-review.md`.
- **Missing-information fallback:** no data → say the review cannot be done from
  projections, and give the smallest tracking setup to have data next time. Never
  review from what the plan predicted.
- **Applies to:** every business type.
- **Evidence:** only observed numbers, each with its source, period, and
  denominator.
- **Boundaries:** analysis only.

## Six stages, kept separate

| Stage | Examples | Not the same as |
| --- | --- | --- |
| Attention | Views, impressions, reach | Unique people |
| Intent | Profile visits, link clicks, saves, inquiries | Qualified demand |
| Acquisition | Sign-ups, first orders, bookings, qualified meetings | Leads |
| Activation | First useful outcome, first visit completed | Sign-ups |
| Revenue | Paid orders, signed projects, contribution | Pipeline |
| Retention | Repeat purchase, week-4 use, renewals | One good month |

Define every metric and its denominator. Views are not unique people. Leads are
not qualified opportunities. Weighted pipeline is not revenue. Gross revenue is
not profit: for retail and ecommerce use contribution after variable costs
(product, packaging, delivery, payment fees, discounts, creator and ad costs).

## Attribution

Use what the business can maintain: UTM links, booking-link sources, coupon or
spoken codes, a CRM source field, a "how did you hear about us?" question.

State the gaps: cross-device behavior, delayed purchases, word of mouth, people
who saw several things. Do not add overlapping sources together and call the sum
unique customers.

## Campaign economics

Count all costs: creator fees (production and posting), tools, ad spend,
production, discounts, product given away, and the owner's time where relevant.
Report cost per usable asset and cost per qualified outcome, with currency.

If a claimed result lacks a denominator or a timeframe ("the campaign made
$10k"), do not compute ROI from it. Ask: over what period, compared with what
baseline, from which customers, after which costs?

## Experiments

Before running, write down (`assets/experiment.md`): hypothesis, variant and
comparison, primary outcome, time window, minimum observations, maximum cost,
stop / continue / change criteria.

When reading results:

- Below the minimum observations, call the result **directional**. Say what you
  would need to see to be more confident, and propose the next test.
- Do not say "statistically significant" without an appropriate analysis and
  enough observations. With small numbers, a difference of a few conversions is
  within noise.
- List confounders: a holiday, weather, a price change, a stock-out, another
  campaign running at the same time, a single outlier post.
- A before/after comparison suggests; it does not prove.

## Review format

1. **What happened** — numbers with sources, period, denominators.
2. **What we can infer** — cautious, with the strength of each inference.
3. **What remains unknown** — and the cheapest way to find out.
4. **What should change** — per experiment: stop, continue, or change; then a
   small next batch (one to three items) sized to the owner's hours.

Also update in memory: customer language heard this period, voice notes, offers
that worked or failed, and lessons with the context in which they held.

## Remember failures

Keep unsuccessful tests with their context. Before proposing a play, check memory
for a prior attempt. If proposing it again, say what is different this time.
