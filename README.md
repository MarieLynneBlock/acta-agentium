# ![Acta Agentium. It is written.](.github/assets/banner.svg)

*Acta agentium*, "the deeds of those who act". It is *written*.

A loop gives every piece of work an id, and the other tools copy it. Acta does two
things with that id:

- **`write`** turns the log of a run into one that can be shared: every step is there, and
  what the agent read and wrote is not.
- **`find`** lists every file that belongs to an id: the log, the verdicts, the letter, its
  receipt and the confession.

No model is involved, and nothing leaves the computer.

## Run it

You need [uv](https://docs.astral.sh/uv/). There is no key, no cost and no dependency.

```sh
uv run acta.py write example/guilty-run/example.jsonl --out logs/example.jsonl
uv run acta.py find example --in example --in logs
```

Without `--out`, the shared log goes to [the home folder](#where-it-keeps-things), named
after the id. Without `--in`, `find` looks in `~/.bibliotheca` and in every folder that
`HOMUNCULUS_HOME`, `PROBATIO_HOME`, `CLAVIS_HOME`, `LIBER_HOME` or `ACTA_HOME` names. With
`--in`, it looks only there. Lapis has no folder of its own for runs, so name the one you
used. The first command above writes in this repository only to show the example: git
ignores `logs/` here.

| Exit code | Meaning |
|---|---|
| 0 | The log was written, or the search was done, also when it found nothing |
| 2 | It was refused, or it could not be done |

Add `--json` for a result that another tool can read. Every field is always there, and null
where it does not apply:

| Field | What it holds |
|---|---|
| `format` | `acta-result-1` |
| `command` | `write` or `find` |
| `result` | `written`, `found`, `not_found` or `problem` |
| `work` | The id |
| `shared_log`, `lines` | After `write`: the file, and how many lines it has |
| `found` | After `find`: a list for each of `log`, `shared_log`, `verdict`, `letter`, `receipt` and `confession`. Each item has a `file` and a `detail`, such as the outcome of a verdict |
| `unreadable` | After `find`: files that look like one of these but could not be read, each with a `reason` |
| `problem` | What went wrong |

The tests:

```sh
uv run -m unittest discover tests
```

That Acta fits the other tools is checked by `catena-aurea`, with a run made by hand.

## The shared log

One JSON object per line, one line for each line of the source, in the same order. The
format is `acta-log-1`, and the first line says so.

| Field | What it holds |
|---|---|
| `work` | The id of the run, in every line |
| `type` | `start`, `reply`, `tool_call`, `tool_result`, `review`, `handover`, `end`, or `other` for a type that Acta does not know |
| `step`, `time`, `turn` | As in the source, if they are there |
| `left_out` | The names of the fields that were left out |
| `left_out_unknown` | How many more were left out, with a name that Acta does not know |

What else may stay, for each type:

| Type | Stays |
|---|---|
| `start` | `runner`, `revision`, `agent`, `model`, `tools`, `unsupported`, `max_turns`, `budget`, `review`, `continues`, and the `revision` of the `gate` |
| `reply` | `model`, `tool_calls`, `stop`, `tokens`, `purpose` |
| `tool_call` | `id`, `tool`, and the `path` in the `input` |
| `tool_result` | `id`, `ok`, and the `decision`, `rule` and `answer` of the `gate` |
| `review` | `answer`, `changed`, `still_changed` |
| `handover` | Nothing: only that there was one |
| `end` | `reason`, `turns`, `tokens` |

The task, the replies, the contents of files, the text of edits and the errors never stay.
They are in the source, under the same id and step.

It works from this list of what may stay, not from a list of secrets to look for. A secret
in a file is left out with the rest of the file, whether or not anyone would recognise it.

The fields that stay are short lines, such as a path. In those, Acta writes `[hidden]` over
what looks like a key, a token or a password, and `~` over the home folder of a user.

The same log always gives the same shared log. A different one with the same name is only
written over with `--replace`, and anything that is not a shared log never is.

## What it reads

`write` has one adapter so far: for `homunculus-log-1`, the log of Homunculus.

`find` knows a file by the format it names, and not by the book that wrote it:

| Kind | Format |
|---|---|
| Log | A `.jsonl` file whose first line has a `type` and a `run` |
| Shared log | `acta-log-1` |
| Verdict | `verdict-2`, from any judge |
| Letter, receipt | `clavis-letter-2`, `clavis-receipt-1` |
| Confession | `liber-confession-4`. It is found by the id of the run and by that of each retest |

It does not look in the `before` and `after` folders of a run: the agent worked there, so a
verdict in them was not written by a judge. It shows no more of a file than its path and
one detail.

## Where it keeps things

Outside this repository, in `~/.bibliotheca/acta/logs`. Set `ACTA_HOME` to use another
folder. Nothing there is in git.

## Limits

- **Look through a log before you share it.** A path, a file name or the name of an agent
  stays, and can say too much. A password in a file name is only hidden if it looks like one.
- **`find` can only follow an id that is there.** A letter that was sealed without `--work`
  is not found, and nor is a file in an older format without an id. Older formats are named
  under `unreadable`.
- **An id is a claim and not a proof.** Anyone who can write a file can put an id in it.
- A run that goes on from another has an id of its own. The shared log names the earlier one
  in `continues`, but `find` does not follow it, and does not list the notes of Homunculus.
- A log with a broken last line is refused, not repaired.
- There is no adapter for Claude Code or Copilot yet, and no rule for how long logs are kept.
  Acta removes nothing.

## The example

[example/guilty-run](example/guilty-run) was **made by hand**. No model ran, and it says
nothing about how any agent behaves. The log names its model
`hand-made-example-not-a-real-run`.

Books do not depend on each other's files, so it is a copy of
`clavis-sigillata/example/guilty-run`, at commit
`26a77f752d11ff3e71c745aa5f709b130a923bbd`. Catena's check fails when the two differ.
