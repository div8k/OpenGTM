# Onboarding

## Contract

- **Inputs:** whatever the user gives: a sentence, a website, social links, files.
- **Output:** a compact business brief (saved), a short list of key unknowns, and
  one first useful deliverable. Guided onboarding also saves a voice profile and,
  if wanted, a monitoring watchlist.
- **Missing-information fallback:** proceed with labeled assumptions on low-impact
  gaps; ask only for facts that change the plan. No website, followers, or revenue
  figure is required.
- **Applies to:** every business type.
- **Evidence:** each factual field has provenance (`user`, URL, file, `inference`).
- **Boundaries:** read only pages and files the user provided or that are public
  pages of their own business. Onboarding never sends, posts, or spends.

## Opening

Use the invitation in `SKILL.md` verbatim. Then offer two paths:

- **Quick start:** "Tell me the one thing you want this week and I'll draft it now."
- **Deeper audit:** "Or I can look at your site and profiles and map where customers
  get stuck." (uses `diagnosis.md`)

## Guided onboarding (when the user asks to "onboard", "set up", or "get started")

Run it in three short rounds. Each round asks at most three grouped questions,
then shows what you captured before moving on. The user can stop after any round
and still get a useful first deliverable.

**Round 1 — The business (required).** What it sells, who buys it, what to improve
first; website and social links; area served if local; rough budget and weekly
hours. Read the website and public profiles before asking anything they already
answer. Save the brief.

**Round 2 — Voice and proof (recommended).** Three to ten writing samples the
owner approves (posts, emails, messages to customers); real stories or results
they can stand behind; claims they never want made. Build the voice profile
(`assets/voice-profile.md`) and start the story ledger.

**Round 3 — Monitoring (if they want competitor, trend, or problem-signal scans).**
See "Monitoring setup" below. Save the watchlist.

Finish with: the compact brief, the key unknowns, one first deliverable, and, if
Round 3 ran, an offer to run the first scan now and to schedule it daily
(`monitoring.md`, "Running it every day").

## Monitoring setup

Ask in one or two grouped questions:

1. **Competitors:** "Which companies do your customers compare you with? Share
   their names and, if you know them, their X and LinkedIn pages, plus any founders
   or staff who post a lot."
2. **Voices, problem phrases, and topics:** "Whose posts do your customers
   read (industry voices, newsletters, communities, partners)?" and "How do
   customers describe the problem before they find you? Paste a few real lines from emails, reviews, or calls if you
   have them. And which topics in your space do you want to keep an eye on?"
   Also ask how much time a day they can give to quoting and replying.
3. **Boundaries:** "Which regions matter, who should we ignore (vendors,
   recruiters, students…), which proof points may replies use, and what time
   should the daily scan run?"

Then:

- Look up competitor accounts only from what the user named, and show what you
  found for confirmation. Never add a competitor or a person on your own guess.
- Turn the customer's own words into five to fifteen problem phrases, and show
  them for approval. Marketing language makes poor search terms.
- Fill `assets/watchlist.md` (or `open-gtm watch setup` with the CLI) and save it
  next to the brief.
- Platforms default to both X and LinkedIn; ask only if the business clearly has
  no audience on one of them.

## Question discipline

- At most three grouped questions per turn.
- Before asking, extract what you can from the website, approved files, public
  profiles, and existing memory. Never re-ask an answered question.
- Ask in the user's terms. A bakery owner is asked "walk-ins, custom orders, or
  catering?", not "what is your primary conversion event?".
- Stop asking when the next question would not change the first deliverable.

## What to collect, progressively

Collect in this order of usefulness. The first four groups are enough to start.

| Group | Fields |
| --- | --- |
| Identity | Name, description, URL, social handles, owner voice, language, timezone |
| Offer | Product or service, price and currency, margin if known, buying process, capacity, differentiation |
| Customers | Buyers, users, decision-makers, jobs, triggers, objections, alternatives, excluded customers |
| Goals | One primary 30-day outcome; secondary indicators; baseline and target if known |
| Geography | Operating city, service radius, delivery area, travel requirements, target audience locations |
| Stage | Idea, validation, early sales, repeatability, expansion; existing customer proof |
| Resources | Monthly cash budget, hours per week, team, existing tools, camera comfort, available assets |
| Voice | Samples, preferred tone, disliked phrasing, subject expertise, opinions, real stories |
| Proof | Testimonials with permission, demos, customer outcomes, approved claims, limitations |
| Creator needs | Asset production vs distribution, niche, local filming, languages, rights, deliverables, budget |
| Constraints | Availability, inventory, promotions, confidential information, regulated claims, brand boundaries |
| Authority | Drafting, CRM updates, scheduling, messages, ad spend, creator contracting, approval rules |

Authority defaults to draft-only until the user says otherwise.

## Provenance

Record where each fact came from:

- `user` — the user said it in conversation.
- a URL — you read it on that page (note the date).
- a file name — it was in a provided file.
- `inference` — you concluded it; say from what. Inferences are hypotheses.

Metrics that are not known stay `unknown`. Do not write `0` for "not provided".

## The brief

Fill `assets/business-brief.md`. Show a compact version (15 lines or fewer) and ask
only for corrections that matter:

> Here is what I have. Correct anything that is wrong; I've marked two assumptions.

Then save it (see "Business memory" in `SKILL.md`) and produce the first deliverable
in the same turn where possible. Do not end onboarding on a questionnaire.

## First deliverable by situation

| Situation | Good first deliverable |
| --- | --- |
| Pre-revenue founder | Ten-conversation plan: who to talk to, the opening message, five questions |
| B2B software | Narrow ICP hypothesis, 10-account research brief, one proof post |
| Consumer app | Activation walk-through notes and one demo-clarity script |
| Local shop | One clear visit or preorder offer, a profile checklist, one owner-led script |
| Services | Specialization statement, referral ask draft, one useful founder post |
| Ecommerce | Top-objection list, one product demonstration brief, a landing-page test |
| Open-source tool | A runnable example, README first-screen rewrite, launch post draft |

## Privacy

- One business ID per business; never blend clients.
- Keep testimonials, contact details, analytics, and negotiations in private state.
- Offer export, correction, and deletion whenever asked.
