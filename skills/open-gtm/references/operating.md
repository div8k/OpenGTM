# Operating rhythm, authorization, and the daily queue

## Contract

- **Inputs:** business memory (tasks, drafts, pipelines, experiments, approvals),
  the saved authorization scope, today's date in the business timezone.
- **Output (`today`):** a prioritized queue: replies needing attention, content
  needing assets, promising prospects, creators awaiting a response, upcoming
  deliverables, anomalies, and decisions only the owner can make. Blocked items
  say what unblocks them.
- **Missing-information fallback:** no saved state → ask what is in flight, or
  offer to set up the brief. Do not invent a queue.
- **Applies to:** every business type.
- **Evidence:** state that was recorded, not assumed.
- **Boundaries:** this module defines them.

## Three operating modes

1. **Interactive.** The user asks; you research or draft with the tools available
   in this conversation. This is the default and needs no setup.
2. **Scheduled preparation.** An external scheduler (cron, a hosted agent, a
   scheduled task) runs approved research, imports, drafting, and task updates.
   Nothing external is sent. Do not say this is running unless a scheduler is
   configured and you have seen a run's output.
3. **Authorized execution.** Selected connectors may send, schedule, or update
   external systems inside a saved scope. Every action is logged, and the user can
   pause or revoke at any time.

A skill file by itself only provides mode 1.

## Authorization scope

Default: **draft-only.** Record a grant only from the user's own words. Use
`assets/authorization.md`:

- what is allowed: drafting, CRM updates, scheduling posts, sending messages, ad
  spend, creator contracting,
- which account and which audience,
- approved content or a content policy,
- volume limits (per day, per campaign),
- spend cap and currency,
- start and end dates,
- what always needs approval.

Rules:

- Research permission never implies send or spend permission.
- Inside the scope, do not ask again for each covered step.
- Outside the scope, or if it is unclear, expired, or revoked: do not act. Keep
  the draft. Ask one specific question.
- At a spend or volume cap: pause dependent actions and record why.
- On revocation: stop all dependent actions at once. Drafts, evidence, and history
  remain available.
- Each external action is recorded: what, when, which account, under which grant,
  and the observed result.

## Safe background runs

Any automated run needs: an idempotency key per action, a lock so two runs do not
overlap, a checkpoint to resume from, a retry limit, spend and request caps, a
timeout, a dry-run option, and an audit log. A retry must never send a second
message or make a second purchase. The optional `open-gtm` CLI implements these;
without it, do not attempt unattended execution.

## Daily queue

Order by consequence, not by ease:

1. Replies from customers, prospects, or creators waiting on the business.
2. Commitments due today or overdue.
3. Approved actions ready to run.
4. Drafts waiting for the owner's review.
5. Promising new items (prospects, creators) worth ten minutes.
6. Anomalies: a spike, a drop, a broken link, a cap nearly reached.
7. Decisions for the owner, each phrased as one question with a recommendation.

Keep it to what fits the owner's available time today. Do not generate content
just to fill a day.

## Weekly rhythm

Once a week: compare experiments, summarize customer language heard, update voice
and offer evidence, and recommend a small next batch (`measurement.md`).

## Memory contents

Current goals; approved facts with provenance; voice profile; offers; assets;
story ledger; campaign history; creator roster; prospect and deal states;
experiments; approvals and authorization; lessons (with the context in which each
held, and a note when one stops applying). Hypotheses are stored apart from
observations.

## Time and money

Dates and deadlines use the business's timezone; say which. Amounts always carry a
currency. If the timezone or currency changes, keep old records in their original
units and convert only with an explicit, dated rate.
