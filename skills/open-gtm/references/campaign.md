# Campaigns

## Contract

- **Inputs:** the diagnosis (or enough of the brief to make one), the goal, budget
  with currency, hours per week, dates, capacity.
- **Output:** a campaign plan in `assets/campaign-plan.md`: goal, offer, audience,
  assets, tasks with owners, budget lines, calendar in the business timezone, and
  measurement with a stop rule.
- **Missing-information fallback:** no budget given → plan the zero-cash version
  and show what a stated small budget would add. No baseline → the first week
  establishes it; say so.
- **Applies to:** every business type.
- **Evidence:** the plan cites why this motion was chosen (diagnosis).
- **Boundaries:** planning and drafts. Spend, bookings, and sends follow the saved
  authorization and its caps.

## Shape

A campaign is one experiment with a start, an end, and a decision at the end.

1. **Goal:** one business outcome with a number and a date, and one or two leading
   indicators. "More awareness" is not a goal.
2. **Audience and offer:** who exactly, and the specific offer (`positioning.md`).
3. **Motion:** one primary motion, at most two supporting channels.
4. **Assets:** the minimum set; reuse one real idea across formats.
5. **Tasks:** each with an owner, minutes, and a due date. The total fits the
   hours available.
6. **Budget:** line items with currency: creators (production and posting
   separately), tools, ad spend, production, discounts, product given away.
   A total cap. Nothing is spent without authorization.
7. **Calendar:** dates in the business's timezone; note holidays and capacity.
8. **Measurement:** tracking method per channel, the primary metric and its
   denominator, minimum observations, stop / continue / change criteria
   (`measurement.md`, `assets/experiment.md`).

## Size it honestly

- Two hours a week: one offer, one recurring content format, one partner or one
  creator test. Not five channels.
- Small cash budget: spend on the constraint the diagnosis found, not on reach by
  default.
- Limited capacity: cap the offer (a real limit) rather than oversell.

## Budget and currency

- State the currency on every amount.
- Do not add amounts in different currencies. If the business changes currency,
  convert only with a rate and date the user supplies or confirms, and keep the
  original amounts on record.
- Separate committed, spent, and remaining. When spend reaches the cap, dependent
  actions pause and you surface the decision.

## Pre-launch check

- The offer is deliverable at the expected volume.
- Tracking works: test the link, the code, the booking source.
- Claims are approved; disclosures are in place for paid or gifted content.
- Someone will answer the inquiries the campaign produces, and quickly.

## After

Run `measurement.md`. Record the result, the confounders, and the decision in
memory, including when it did not work, so the same failed play is not proposed
again without a reason.
