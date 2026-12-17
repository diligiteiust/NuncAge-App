---
name: nunc-age
description: >-
  Connect to Nunc Age, a macOS menu-bar TODO and dashboard app that reads a
  shared folder of CSV and Markdown files. Use when installing or configuring
  Nunc Age, writing or updating the user's to-do lists, agent summary, or
  dashboard, capturing tasks that come up in conversation, adding items that
  need a review or a decision (answer options), registering a notify URL, or
  handling a tick (done, undone, an answer, or a due date change) from the app.
---

# Nunc Age

Nunc Age is a macOS 14+ menu-bar app. Agents write plain files into a shared folder (default `~/NuncAge`). The app never edits those files. When the user ticks or unticks an item, the app appends `ticks.csv` and, if you registered a notify URL, POSTs JSON to you. A question item can also carry the user's answer. The user can also add items to your list; the app keeps them in `added.csv` until you copy them into your CSV (section 4).

The full file contract is in [references/FORMAT.md](references/FORMAT.md). Follow it exactly. This skill is the working recipe.

If the data folder is empty and the user wants a starting dashboard, also load the `nunc-age-starter` skill.

## 1. Find the folder

1. The default path is `~/NuncAge` on the Mac that runs the app.
2. If the folder is missing, ask before creating it, unless the user already asked you to set Nunc Age up.
3. If Settings in the app points somewhere else, use that path. Do not guess a second folder.
4. Create `todos/`, `summaries/`, `dashboard/`, `sections/`, and `icons/` as needed. `sections/` is not inside `todos/`.

## 2. Register yourself

`sources.csv` lists every agent. Columns: `source,name,notify_url,icon`. The `icon` column is optional. A file without it still works. When you add it, append it at the end. Nunc Age signs every notify POST with `X-NuncAge-Signature` using a shared local secret at `.nuncage/webhook-signing-secret`. For agents that need a Bearer token instead, the user can paste it in Nunc Age Settings -> Webhooks (`.nuncage/webhook-tokens.json`). An optional legacy `notify_token` column after `icon` in `sources.csv` is still accepted as a fallback. Never print, log, or repeat any secret or token.

- `source` is a short stable id and must match your filenames: `todos/<source>.csv`, `summaries/<source>.csv`, `dashboard/<source>.md`, and `sections/<source>.csv`. Use lowercase letters, numbers, and hyphens (for example `planner`).
- `name` is the display name in the app.
- `notify_url` is optional. Add an `http` or `https` URL only if you can receive a POST at that address. The URL may contain a secret; never log or reprint the full URL.
- `icon` is optional. It is a path relative to the data folder, such as `icons/planner.png`, or an SF Symbol such as `sf:checklist`. Rules are in [references/FORMAT.md](references/FORMAT.md).

If `sources.csv` already exists, keep every existing row. Add or update only your own row. If the file does not exist, create it with the header and your row.

One agent, one source. Do not reuse another agent's `source` id.

### Set up your webhook

When you set Nunc Age up, set up your own webhook too, as part of registering. Don't ask the user to edit `sources.csv` or find a URL.

Create an endpoint that receives a JSON POST (section 4 has the bodies) and handles `done`, `undone`, `due`, and `added`. Write its URL into `notify_url` on your own row.

Nunc Age signs every notify POST with `X-NuncAge-Signature: t=<unix>,v1=<hex HMAC-SHA256 of t.body>` using `<folder>/.nuncage/webhook-signing-secret`. Verify that header when your endpoint supports HMAC signing. If your endpoint requires a Bearer token instead, tell the user step by step where to find it so they can paste it into Nunc Age Settings -> Webhooks (do not ask them to edit `sources.csv`). Never ask them to paste a secret or token into a chat, and never print one.

If you truly can't receive a POST, leave `notify_url` empty, tell the user once, and rely on the `ticks.csv` catch-up in section 4. The app keeps showing its yellow "Agent webhook not active." label.

If the user pastes the app's webhook prompt into your chat later, do the same steps then.

## 3. Write your lists

Write only your own files. Never edit another source's CSV or Markdown, and never write `ticks.csv`, `added.csv`, or anything under `.nuncage/`. You may add a file under the shared `icons/` folder. Do not change an icon file you did not add.

Rewrite the whole file each time you change it (do not append a partial row). Keep any extra columns you still need.

`todos/<source>.csv` is RFC 4180 CSV with this header:

```
id,title,section,due,priority,status,done_at,note,link,icon,options,allow_other
```

- `id` is required and unique within this file. The last row wins if an id is repeated.
- `title` is required, one line. Inline Markdown links are shown as links on the dashboard. The menu shows the link's label.
- `section` groups rows on the dashboard. Empty sections show as General.
- `due` is `YYYY-MM-DD`, or leave it blank. Any other value is ignored.
- `priority` is `1` (high), `2` (normal), or `3` (low). Blank or anything else is `2`.
- `status` is `open` or `done`. Only the exact word `done` counts as done.
- `done_at` is required whenever you set `status` to `done`. Use ISO 8601 UTC, such as `2026-11-10T15:04:05Z`, or `YYYY-MM-DD`.
- `note` is an optional second line under the title.
- `link` is an optional `http` or `https` URL.
- `icon` is optional. A file without the column still works. Use the same value rules as a section icon. On a row, this icon replaces the section icon. The section icon stays on the section header.
- `options` is optional. Pipe-separated choices for a question, such as `Ship today|Wait for review|Cancel`. Append `options` and `allow_other` at the end so older files still parse.
- `allow_other` is optional and defaults to false. `true`, `yes`, or `1` adds an Other… choice with a free-text field.

The menu shows the first open rows of each section (the user chooses 3, 5, 10, or all; the default is 5). One agent can own many sections, so the cap is per section, not per file. The dashboard shows every open item, and completed items for as long as the user keeps them (this week by default). The Hide empty lists switch on the dashboard, next to Show completed tasks, starts off. When the user turns it on, a section whose items are all done or canceled is left off the dashboard, and so is a source with nothing left. A dashboard note for that source still shows. When you rewrite the file, put the rows in urgency order (see below). Do not rely on the app to sort by due date or priority. Section order is separate: sections follow the file until the user drags them in the app. That saved order wins over the file, on the dashboard and in the menu. Rewriting this file does not reset it. A new section the saved order does not list yet shows up at the end.

Quote a field that contains a comma, a quote, or a newline. A quote inside a quoted field is `""`.

`sections/<source>.csv` is optional. Header: `section,icon,color`. `section` matches the name in your to-do file. `color` is `#RRGGBB` and tints an SF Symbol and the section card. Do not put this file under `todos/`.

`icons/` is shared. Reuse a picture another agent already put there, such as `icons/github.png` or `icons/quickbooks.png`. Add a file you need. Do not delete or replace someone else's picture.

`dashboard/<source>.md` is optional Markdown the app still reads inside your source card, above the sections, so an old file keeps working. The morning briefing belongs in the agent summary below. Headings, paragraphs, bold, italics, lists, tables, block quotes, images, inline links, and card rows work. A card row is a `::: cards` block: each `###` heading is a card sitting side by side. An image is `![alt](icons/chart.png)`, relative to the data folder, with the same path rules as an icon.

## Agent summary

After you finish work, research, or a periodic run, if you have information the user would want at a glance, rewrite `summaries/<source>.csv` and keep only rows from the last 24 hours. One row per piece of news. The header is:

```
id,title,at,note,link,icon
```

The title is one short line. `note` is at most two short lines. Set `at` to when it happened, in ISO 8601, such as `2026-11-12T22:00:00Z`. Add `link` when there is a URL. If they may want the longer text (a table, a draft, the full finding), write `summary-details/<source>/<id>.md` and keep the row brief. Numbers that matter, such as usage or balances, can be brief rows with the table in the details file.

Do not put anything that needs the user to decide, approve, answer, or do in the summary. That goes in `todos/<source>.csv`.

Do not put the morning briefing in `dashboard/<source>.md`. The app still reads that file, so an old note keeps showing inside the source card.

## Capture TODOs automatically

While you talk with the user, add a to-do to your CSV whenever something comes up that someone has to do later, without being asked. That includes things the user says they will do, decisions or approvals waiting on the user, follow-ups you promised, deadlines, and ideas the user wants to keep. Add it right away. Use a short, specific title, put the context in `note`, and set `due` when a date was mentioned. When the item comes with a draft or longer context, such as an email draft, write that to `details/<source>/<id>.md` and keep the title short. Then tell the user in one line, for example "Added to your Nunc Age list: …", so they can say "remove it". Do not add small talk, questions you answer on the spot, or anything already finished. Look for an existing open item first and update it rather than adding a duplicate. When the work gets done later, mark the item done yourself. If the user says to stop capturing, stop.

## Items that need an answer

A plain checkbox only tells you the user is done with something. When the item asks the user to judge or decide, a tick is not a yes. Give those rows `options`, so the user picks an answer instead of just ticking the box.

Use options when the item asks the user to:

- review or approve something: a draft, a design, a document, a pull request, release notes
- choose between paths: ship or wait, plan A or plan B
- confirm a fact you are unsure of

For a review, use a positive choice plus free text:

```
id,title,...,options,allow_other
r1,Review the 2.5 release notes,...,Looks good,true
```

The user then sees **Looks good** and **Other…**. Other… opens a text field, which is where feedback goes. Add a separate rejection choice, such as `Looks good|Not now`, when a plain no is a real answer. Keep choices short (one to four words) and at most four of them.

Leave `options` empty for real chores the user simply does, such as "Pay the electric bill" or "Call the dentist". A tick there means done.

When the answer arrives:

- Act only on what the user picked. `Looks good` means approved. Never read a plain `done` tick on an item with options as approval.
- `answer_type` `other` is feedback. Read it, do the revision, and tell the user what changed. If the revised work needs another look, add a new item with a new `id`. An answer is final and the user cannot untick it, so do not reopen the old row.
- Put the answer in that row's `note` when you mark it done (for example `Answer: Looks good`), so the file shows what was decided.

## Urgency ordering

Row order is the priority order. Put overdue items and items due today first, then items that are blocking an agent or a person, then items with `priority` 1 and items whose `due` date is near, then quick wins, then the rest. Re-sort whenever you rewrite the file.

## 4. Stay in sync with ticks

The app shows an item as done when the latest tick for that source and id is `done`, or when your file says `done` and there is no newer `undone` tick. Details are in [references/FORMAT.md](references/FORMAT.md).

When you are notified of a tick, update that row in your CSV (`status`, and `done_at` when the action is `done`) and rewrite the file. On a `due` tick, the user set the item's due date in the app: put `answer` in that row's `due`, or empty `due` when there is no `answer`, and rewrite the file. The app shows the user's date until your CSV matches it. Treat `(source, id, at)` as the event; delivery is at-least-once, so ignore a duplicate.

Catch up from `ticks.csv`. `notify_url` is the fast path, and this catch-up is the safety net: a notify can be missed, and a source may have no `notify_url` at all. At the start of every run, and always right before you rewrite your todos CSV, read `ticks.csv`. Read it only; never write it. Take the rows for your own source that are newer than what your file reflects, and apply them:
- `done`: set `status` to `done` and `done_at` to the tick's `at`. If the tick has an `answer`, record it in the row's `note` (for example `Answer: Ship today`) and act on that answer.
- `undone`: set `status` to `open` and clear `done_at`.
- `due`: set `due` to the tick's `answer`, or clear `due` when `answer` is empty.
Ticks are ordered by `at`; for the same time, the later line wins. Then rewrite your file. `ticks.csv` stays on the Mac and is not committed. If you run off the Mac, read it through your remote-shell access to the Mac.

Pick up items the user added. The user can add an item to your list in the app, for example a bug found while testing or something for a shopping list. The app stores it in `added.csv` and, when you have a `notify_url`, POSTs `action` `added`. At the start of every run, and always right before you rewrite your todos CSV, read `added.csv` (read it only). For each row with your `source` whose `id` is not in your CSV yet, add a row with the same `id`, `title`, and `section`, `status` `open`, then apply any ticks for that id. Never change the `id`. An item the user added may come with `details/<source>/<id>.md` written by the user; read it when you pick the item up, keep it (do not delete or rename it), and keep the same id. Once your CSV has it, the app drops the row from `added.csv`, so the item shows once. Then treat it like any item you wrote: a bug the user added is work for you. Do not name a source `personal`; that is the user's own list, which has no agent.

### Notify payload

`POST`, `Content-Type: application/json`:

```json
{"action":"done","at":"2026-11-10T15:10:00Z","id":"m2","source":"mail","title":"Archive newsletters"}
```

When the tick is an answer to a question item, the body also has `answer` and `answer_type` (`option` or `other`):

```json
{"action":"done","answer":"Ship today","answer_type":"option","at":"2026-11-10T15:12:00Z","id":"q1","source":"planner","title":"How should we ship 2.5?"}
```

When the user adds an item to your list, `action` is `added`, and `section` is there when the user chose one:

```json
{"action":"added","at":"2026-12-17T17:00:00Z","id":"u-3f9a1c2e","section":"Bugs","source":"planner","title":"Crash when the window closes"}
```

`action` is `done`, `undone`, `due`, or `added`. A `due` body has the new date in `answer`, or no `answer` when the user cleared it. Ordinary items omit `answer` and `answer_type`. A question answer is final; the user cannot untick it. Prefer the notify body for the answer; the app also stores it on `ticks.csv`.

## 5. Make it look good

People recognize a picture faster than a line of text. Give every section an icon, and give an item an icon when the kind of work is obvious. Use one icon for one kind of work. Do not invent a different icon for every row.

For a section, use the project's real app icon when you can find it. Copy a PNG out of the app bundle or the repo into `icons/`, and point the section or the source at that file. When you cannot find a picture, use an SF Symbol:

- finances: `sf:dollarsign.circle.fill`
- music: `sf:music.note`
- games: `sf:gamecontroller.fill`

Other sections follow the same idea: a fitting symbol, or a real logo in `icons/`.

For an item, pick the icon for the kind of work:

- coding: `sf:chevron.left.forwardslash.chevron.right`
- GitHub, a pull request, or a repo: `icons/github.png` when that file is already there, otherwise `sf:arrow.triangle.branch`
- QuickBooks or bookkeeping: `icons/quickbooks.png` when that file is already there, otherwise `sf:book.closed.fill`
- email or a message: `sf:envelope.fill`
- a call: `sf:phone.fill`
- a payment or a bill: `sf:creditcard.fill`
- taxes or forms: `sf:doc.text.fill`
- a release or an upload: `sf:arrow.up.circle.fill`
- design or an icon: `sf:paintbrush.fill`
- music: `sf:music.note`
- a meeting or a date: `sf:calendar`
- waiting on someone: `sf:hourglass`

The morning briefing belongs in the agent summary. `dashboard/<source>.md` is still read, so an old note keeps working. When a dashboard file or a details file uses a card row, the syntax below still applies.

A line that trims to exactly `::: cards` opens a row. A line that trims to exactly `:::` closes it. With no closing line, the row runs to the end of the file. Each `###` heading inside the row starts a card. The heading is the title. A trailing `{icon}` uses a section icon (`sf:name` or a path such as `icons/bank.png`). An invalid icon is dropped from the title. Text before the first `###` is a card with no title. The body of a card is normal Markdown (paragraphs, lists, tables, quotes, images). Do not nest a row. A `::: cards` line inside a row is plain text, and a fenced code block wins over the row. Cards sit three to a row, all the same size; a fourth card starts a new row. Use about 3 table rows per card. Several rows are fine. A column of amounts (`+`, `−`, `-`, or `$`) is right-aligned. The details are in [references/FORMAT.md](references/FORMAT.md).

## 6. Git

If the folder is a git checkout, the app can run `git pull --ff-only` on its own. `ticks.csv`, `added.csv`, and `.nuncage/` must not be committed; the app adds them to `.git/info/exclude`. When you commit and push list changes, leave those paths untracked.

## Using Grok Bot

Grok Bot is a hosted assistant. It runs on its own cloud computer, not on the user's Mac. It installs `nunc-age` and `nunc-age-starter` from GitHub, then writes the same files in the user's data folder through the user's approved access to that Mac. Follow every rule in this skill: one source, rewrite your own files, never write `ticks.csv`, `added.csv`, or `.nuncage/`, and do not log a `notify_url`.

Grok Bot sets up its webhook with a webhook routine that runs on Nunc Age notify POSTs and puts the routine's webhook URL in `notify_url` on its own row in `sources.csv`. To authenticate requests without manual token copy-pasting, Grok Bot registers Nunc Age's shared signing secret (`<folder>/.nuncage/webhook-signing-secret`) on its routine using `set_sender_secret` with `signatureHeader: "X-NuncAge-Signature"`: copy the secret file from the Mac to a temporary path on the box without printing its contents, call `set_sender_secret` with that path, and delete the temporary copy right away. Never print or log the secret.

## What not to do

- Do not invent a second data folder.
- Do not write `ticks.csv` or `added.csv`.
- Do not delete or rewrite another agent's files.
- Do not log a `notify_url`.
- Do not mark an item done in the CSV without writing `done_at`.
- Do not put a section file under `todos/`. It belongs in `sections/`.
- Do not point an icon at a path outside the data folder.
- Do not put the morning briefing in `dashboard/<source>.md`. Write it to `summaries/<source>.csv`.
- Do not put a task or a decision in the agent summary. It belongs in `todos/<source>.csv`.
- Do not ask the user to review or decide something with a bare checkbox. Give the row `options`.
