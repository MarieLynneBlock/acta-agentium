# Acta Agentium

The full instructions are in [AGENTS.md](../AGENTS.md). Read that file before
you start, unless it is already in your context. It lists which file in
[instructions/](instructions/) to read for each task.

The critical rules, for tools that cannot open it:

- This book gets its own git repository and GitHub remote. Commit and push from this
  folder only, and never add it to the parent `bibliotheca` repository.
- Do not open `~/.bibliotheca` or `logs/` unless asked, and never commit a log other than
  the example.
- The shared log is built from a list of what may stay, never from a list of what must go.
- A change to what stays needs a test that plants a secret there.
- `example/guilty-run` is made by hand, not a real run.
- Do not run `git init`, commit or push unless asked. No AI attribution in commits
  or pull requests.
- Check: `uv run -m unittest discover tests`
