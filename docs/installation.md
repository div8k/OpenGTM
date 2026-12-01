# Installation

OpenGTM has two parts. You can use the first without the second.

| Part | What it is | Needs |
| --- | --- | --- |
| **The skill** (`skills/open-gtm/`) | Instructions, references, templates, and examples Claude reads | Nothing else |
| **The toolkit** (`open-gtm` CLI) | Optional private state, creator ranking, authorization, research pipeline | Python 3.10+ |

Installing in one place does **not** install it anywhere else. Claude Code on
your computer, claude.ai / the Claude desktop app, and the Claude API each have
their own install path, described below.

First, get the code:

```bash
git clone https://github.com/div8k/OpenGTM.git
```

```bash
cd OpenGTM
```

---

## 1. Claude Code — personal (all your projects)

Copies the skill to `~/.claude/skills/open-gtm/`.

macOS / Linux:

```bash
scripts/install-claude-code.sh --personal
```

Windows (PowerShell):

```powershell
.\scripts\install-claude-code.ps1 -Personal
```

Or copy by hand: put the `skills/open-gtm` folder at
`~/.claude/skills/open-gtm` so that `~/.claude/skills/open-gtm/SKILL.md` exists.

## 2. Claude Code — one project (shared with your team)

Copies the skill to `<project>/.claude/skills/open-gtm/`. Commit that folder so
everyone working on the project gets it.

```bash
scripts/install-claude-code.sh --project /path/to/your/project
```

Business data is never stored inside the project: the skill keeps it in
`~/.open-gtm/businesses/` (or `OPEN_GTM_HOME`), so committing the skill folder
cannot leak it.

### Using it in Claude Code

Start a new session, then either:

- type `/open-gtm` followed by your request, or
- just ask, for example "Write three LinkedIn hooks about our new booking page".
  Claude loads the skill when the request matches its description.

To update later, pull the repository and re-run the install script with `--force`.

> Cloud and Cowork sessions do not read `~/.claude/skills/` on your machine. They
> load the skills enabled on your claude.ai account; use section 3 for those.

---

## 3. claude.ai and the Claude desktop app (upload)

1. Build the upload ZIP (needs Python 3.10+; no other dependencies):

   ```bash
   PYTHONPATH=src python3 -m open_gtm package --target claude
   ```

   This writes `dist/open-gtm-skill.zip`, which contains a single top-level
   `open-gtm/` folder with `SKILL.md`, `references/`, `assets/`, and `examples/`.
   The command validates the skill first and refuses to package private data,
   `.env` files, or anything that looks like a secret.

   You can also download the ZIP from the latest CI run on
   https://github.com/div8k/OpenGTM/actions (artifact `open-gtm-skill`).

2. Make sure **code execution** ("Code execution and file creation") is turned on
   in your Claude settings. Custom skills require it.

3. Open **Customize → Skills** (https://claude.ai/customize/skills), upload
   `open-gtm-skill.zip`, and turn the skill on.

4. Start a new chat and ask a GTM question.

On Team and Enterprise plans an admin may manage skills for the organization
instead. Upload requirements and the menu location can change; if something looks
different, check Claude's help article "How to create custom skills".

### Remembering your business between chats

Chat surfaces may not keep files between conversations. The skill will show you a
compact business brief; save it (for example in a Claude Project's knowledge) and
share it at the start of later chats.

---

## 4. Claude API (Agent Skills)

Upload the same ZIP through the Skills API and attach it to requests that use the
code execution tool. See Anthropic's Agent Skills API documentation for the current
calls. The skill's frontmatter uses only fields the upload accepts (`name`,
`description`, `license`, `metadata`), and `open-gtm validate` checks this.

---

## 5. The optional toolkit

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

(Windows: `.venv\Scripts\activate`)

```bash
pip install -e .
```

```bash
open-gtm --help
```

Install from the cloned repository (`-e .`): research search reads the seed
register from `data/seed/` in the clone.

Private state goes to `~/.open-gtm` by default. Change it with the
`OPEN_GTM_HOME` environment variable. Keep it outside any Git repository.

Quick check that everything works:

```bash
open-gtm validate
```

```bash
python -m unittest discover -s tests -t .
```

For the paid model-based evaluations only:

```bash
pip install -e ".[evals]"
```

---

## Uninstall

- Claude Code personal: delete `~/.claude/skills/open-gtm`.
- Claude Code project: delete `<project>/.claude/skills/open-gtm`.
- claude.ai: remove the skill under Customize → Skills.
- Toolkit: `pip uninstall open-gtm`. Your data stays in `~/.open-gtm` until you
  delete it (or run `open-gtm business delete --business <id> --yes` per business).
