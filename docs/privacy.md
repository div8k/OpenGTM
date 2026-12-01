# Privacy

- **No telemetry.** Nothing is sent anywhere unless you run a command that fetches
  a page you listed, or you add a connector.
- **Where data lives.** Business state: `OPEN_GTM_HOME/businesses/<id>/` (default
  `~/.open-gtm`). Research database: `OPEN_GTM_HOME/research/corpus.db`. Neither is
  in the repository.
- **Separation.** Each business has its own folder; nothing is shared between them.
- **Export, correct, delete.** `open-gtm business export`, `business set`,
  `business delete --yes`.
- **Creator and prospect data** stays in your private state. Only publicly listed
  business contacts are recorded, with where they were listed. Email addresses are
  never guessed.
- **Packaging guard.** Files marked `"private_state": true`, `.env` files, and
  likely secrets make packaging and the CI secret scan fail.
- **Monitoring** stores post links, short summaries in Claude's own words, scores,
  and engagement counts as seen, not full post text or scraped profiles. Personal
  contact details of people who post are never collected.
- **Examples** in this repository are fictional.
