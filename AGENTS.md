# Acta Agentium

Read [README.md](README.md) first, then [acta.py](acta.py). The code is one file: what may
stay, the adapter for Homunculus, writing the shared log, finding, the command line.

## Always

- Do not open or quote `~/.bibliotheca` or `logs/` unless asked, and do not run `find`
  without `--in`, which searches it. Never commit a log other than the example.
- The shared log is built from a list of what may stay. Never turn that into a list of what
  must go. A new field stays out until somebody decides that it may stay.
- A change to what stays, or to the patterns, needs a test that plants a secret there.
- A problem or a result never quotes the content of a log.
- Acta makes no id. It copies the `run` of the loop as `work`.
- Acta reads the files of other books and never changes one.
- When a file might belong to an id but cannot be read, `find` says so. It never passes over
  it in silence.
- A test never uses the real home folders: give `--out` and `--in`.
- A change to the fields of the shared log or of the JSON result needs a new `format` name.
- Exit codes: 0 when done, 2 when refused or not possible. The JSON result says the same.
- The same log always gives the same shared log: no clock, no random values.
- Never call a shared log safe. It leaves out what the list does not name, and a person
  still looks through it.
- `example/guilty-run` is made by hand. Never present it as a real run or count it as one.
- Keep it one code file that can be read in one sitting, and no dependency without asking.
- Out of scope unless asked: a viewer, weighing costs, judging an agent, sending a log
  anywhere.
- Nothing may depend on one tool: no hooks, slash commands or settings that only
  Claude Code or only Copilot understands.
- Use British spelling in prose. Plain names in the code: the Latin belongs in the README.
- Do not run `git init`, commit or push unless asked.
- Check: `uv run -m unittest discover tests`

## Before you

Read the file for the task first. Not every tool loads these by itself.

| Before you | Read |
|---|---|
| Commit | [commits.instructions.md](.github/instructions/commits.instructions.md) |
| Create a branch | [branches.instructions.md](.github/instructions/branches.instructions.md) |
| Open or edit a pull request | [pull-requests.instructions.md](.github/instructions/pull-requests.instructions.md) |

The paths start at this book's root, the folder that holds `acta.py`.

## About these files

Edit this file first. `.claude/CLAUDE.md` is a symlink to it, for Claude Code.
`.github/copilot-instructions.md` points here and repeats the critical rules, for
Copilot tools that do not read `AGENTS.md`. Rules for one topic go in
`.github/instructions/`, with a row in the table above.
