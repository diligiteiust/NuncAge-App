# Nunc Age file format

Nunc Age reads a folder of plain files. Any agent — a script, a bot, Claude Code, or something else — can feed it. Nothing in this format is specific to one agent.

The app never edits agent files. The only files it writes are `ticks.csv`, `added.csv`, and, under `.nuncage/`, a private retry queue and the user's section order (`section-order.json`).

## Folder

The default folder is `~/NuncAge`. The path is configurable in Settings.

```
NuncAge/
  todos/<source>.csv
  summaries/<source>.csv
  summary-details/<source>/<id>.md
  dashboard/<source>.md
  sections/<source>.csv   # optional icons and colors for sections
  details/<source>/<id>.md # optional longer Markdown for one to-do item
  icons/                   # optional shared pictures
  sources.csv
  ticks.csv          # written only by the app; do not commit it
  added.csv          # written only by the app; do not commit it
  .nuncage/          # written only by the app; do not commit it
```

`<source>` is the file name without the extension. `todos/planner.csv` is source `planner`. One file per agent. Only that agent writes it, and it rewrites the whole file each time.

`sections/` is not inside `todos/`. A CSV under `todos/` is a source. A CSV under `sections/` only describes that source's sections.

`icons/` is shared. Several sources can point at the same file, for example `icons/github.png` or `icons/quickbooks.png`. Do not delete another agent's file there.

## todos/<source>.csv

RFC 4180 CSV with a header row. Quote a field that contains a comma, a quote, or a newline. A quote inside a quoted field is `""`.

Unquoted fields are trimmed. Quote a field when the leading or trailing spaces matter. A quote that is never closed is treated as closed at the end of the file.

| Column | Required | Meaning |
| --- | --- | --- |
| `id` | yes | Unique within this file. The last row wins if an id is repeated. |
| `title` | yes | One line. Inline Markdown links are shown as links on the dashboard. |
| `section` | no | Group name on the dashboard and in the menu. Empty sections are labeled General. |
| `due` | no | `YYYY-MM-DD`. Anything else is ignored. |
| `priority` | no | `1` high, `2` normal, `3` low. Blank or any other value is `2`. |
| `status` | no | `open` or `done`. Only the exact word `done` counts as done. |
| `done_at` | no | When the agent marked it done. ISO 8601, see below. |
| `note` | no | Optional second line under the title. May contain newlines if quoted. |
| `link` | no | Optional `http` or `https` URL. The app opens it from the row. |
| `icon` | no | Optional icon for this item. Same rules as a section icon, below. |
| `options` | no | Optional choices for a question item, separated by `|`, such as `Ship today|Wait for review|Cancel`. Empty parts are ignored. |
| `allow_other` | no | Optional. `true`, `yes`, or `1` adds an Other… choice with a free-text field. Anything else, including a blank, is false. |

Unknown columns are ignored, so the format can grow. When you rewrite the file, keep any extra columns you still need. The header names are lowercase. `id` has to be present. A file with no `icon`, `options`, or `allow_other` column still works. Append those optional columns at the end so older files still parse. A missing or invalid icon is left blank. The app does not warn about it.

On a row, the item icon is shown in place of the section icon. The section icon stays on the section header.

`done_at` accepts:

- `YYYY-MM-DD` (the start of that day in the user's local time zone)
- `YYYY-MM-DDThh:mm:ssZ`
- fractional seconds, such as `YYYY-MM-DDThh:mm:ss.sssZ`
- a numeric offset, `+hh:mm`, `+hhmm`, or the same with `-`

The app writes timestamps as UTC, for example `2026-11-10T15:04:05Z`.

### Example

```csv
id,title,section,due,priority,status,done_at,note,link,icon,options,allow_other
p1,"Read the [format spec](https://example.com/format)",Reading,2026-11-09,1,open,,,"https://example.com/format",sf:book.fill,,
p2,Draft the weekly note,Writing,2026-11-10,2,open,,"Bring the comma, and keep going",,sf:pencil,,
q1,How should we ship 2.5?,Writing,,2,open,,Pick one or type your own,,sf:questionmark.circle,"Ship today|Wait for review|Cancel",true
```

See `samples/todos/` for a full folder.

## How done is decided

The app shows an item as done when either of these is true:

- The latest tick for that source and id is `done`.
- The file says `status` `done`, and there is no newer `undone` tick.

Ticks are ordered by `at`. If two ticks have the same time, the later line in `ticks.csv` wins. A later `undone` wins over an earlier tick.

An `undone` tick is newer than the file when its time is greater than or equal to `done_at`. If the file says `done` but `done_at` is missing, an `undone` tick wins. If the agent rewrites the file as `done` with a `done_at` later than the untick, the file wins again.

Write `done_at` whenever you set `status` to `done`. The menu does not list completed items. The dashboard shows a completed item when it falls in the range chosen in Settings (this week by default). A completed item with no timestamp is shown only when that range is always.

An item with `options` or `allow_other` is a question. The checkbox stays off until the user picks a choice or types Other text. Once a question is ticked, the answer is final: the checkbox and the pop-up lock, and the item cannot be unticked. Ordinary items can still be ticked and unticked. Answering is a premium feature, like ticking. Free can still read the question and its options.

## Due dates set in the app

With Premium, the user can set, change, or clear an item's due date on the dashboard. The app does not edit your CSV. It keeps the user's date in `.nuncage/due-overrides.json` and shows it in place of your `due`, appends a `due` tick, and notifies you. Once your CSV has the same `due` (or no `due`, when the user cleared it), the app drops its copy and your file is in charge again.

## ticks.csv

The app appends this file. Agents do not write it. Agents read it to catch up on ticks they were not notified of: at the start of every run, and always right before rewriting their todos CSV, they read `ticks.csv` (read-only), take the rows for their own source that are newer than what their file reflects, apply them (`status`, `done_at`, `due`, and a question's `answer` in `note`), and act on answers. Agents running off the Mac read it through their remote-shell access.

```csv
at,source,id,action,answer,answer_type
2026-11-10T15:10:00Z,mail,m2,done,,
2026-11-10T15:12:00Z,planner,q1,done,Ship today,option
2026-11-10T15:14:00Z,planner,p1,due,2026-11-20,
```

`action` is `done`, `undone`, or `due`. On a `due` tick, `answer` is the date the user chose (`YYYY-MM-DD`), or empty when they cleared it. `answer` and `answer_type` are filled when the user answers a question item. `answer_type` is `option` when they picked a listed choice, or `other` when they typed free text. They are empty on ordinary ticks. The usual header is `at,source,id,action,answer,answer_type`. Older files that still use `at,source,id,action` are read, and they stay in that form until a question is answered.

## added.csv

The user can add an item to any list in the app. The app keeps those items in `added.csv` and shows each one in its list, marked "waiting for agent", until the agent copies it into its own CSV. Agents read this file and never write it.

```csv
at,source,id,title,section
2026-12-17T17:00:00Z,planner,u-3f9a1c2e,Crash when the window closes,Bugs
2026-12-17T17:05:00Z,personal,u-91b0d4aa,Buy stamps,
```

The app makes the `id`, which starts with `u-`. `section` may be empty (General) or a section the list does not have yet.

When the user adds an item, the Add Item panel offers an optional multiline "Details" field. If the user types details, the app writes them to `details/<source>/<id>.md` using the same `source` and `id` as the new row in `added.csv`, so the item shows a Details control right away even while it is still waiting. When details are left empty, no file is written.

At the start of every run, and always right before rewriting its todos CSV, an agent reads `added.csv` along with `ticks.csv`. For each row whose `source` is its own and whose `id` is not in its CSV yet, it adds a row with the same `id`, `title`, and `section` and `status` `open`, then applies any ticks for that id. The `id` must stay exactly as it is, because ticks the user already made on the item use it. Once the agent's CSV has the id, the app drops the row from `added.csv` and shows only the agent's row, so the item is never shown twice. From then on the agent's CSV owns the item like any other.

`personal` is the user's own list. It has no agent. Its items stay in `added.csv`, the user can tick, date, and remove them, and no notify is sent. Do not name a source `personal`.

## Notify

`sources.csv` names each agent and, optionally, where to tell it about ticks. `icon` is optional. Files that do not have that column still work.

```csv
source,name,notify_url,icon
planner,Planner,https://example.com/hooks/planner?token=example-token,sf:checklist
mail,Mail,,sf:envelope.fill
```

`notify_url` is optional. It contains its own secret. The app never logs the full URL.

Every notify POST carries an `X-NuncAge-Signature` header signed with a shared per-folder HMAC-SHA256 secret stored in `.nuncage/webhook-signing-secret` (mode `0600`, auto-generated on first use and excluded from Git). The header uses Stripe-style format:

```
X-NuncAge-Signature: t=<unix_seconds>,v1=<hex_hmac_sha256>
```

Here `t` is the Unix timestamp in whole seconds and `v1` is the lowercase hex HMAC-SHA256 digest of `"<t>." + raw_body` using the trimmed UTF-8 secret from `.nuncage/webhook-signing-secret`. Grok Bot registers this secret automatically on its webhook routine using `set_sender_secret` with `signatureHeader: "X-NuncAge-Signature"`.

For agents that require an `Authorization: Bearer <token>` header instead of HMAC signing, users can save an optional per-agent token in Nunc Age **Settings → Webhooks** (stored locally in `.nuncage/webhook-tokens.json`, mode `0600`, excluded from Git). When a token is set in Settings for a source, the app sends `Authorization: Bearer <token>` alongside `X-NuncAge-Signature`.

`notify_token` in `sources.csv` (optional column after `icon`) remains supported as a legacy fallback when no Settings token is set for that source. Tokens are read when the POST is sent and are never stored in the retry queue. Never print or log any signing secret or Bearer token.

```csv
source,name,notify_url,icon,notify_token
planner,Planner,https://example.com/hooks/planner,sf:checklist,example-token
```

When the user ticks, unticks, or changes a due date, the app appends `ticks.csv` and, if that source has a usable `http` or `https` notify URL, POSTs JSON. When the user adds an item to an agent's list, the app writes `added.csv` and POSTs the same way:

```json
{"action":"done","at":"2026-11-10T15:10:00Z","id":"m2","source":"mail","title":"Archive newsletters"}
```

When the tick is an answer to a question item, the body also has `answer` and `answer_type`:

```json
{"action":"done","answer":"Ship today","answer_type":"option","at":"2026-11-10T15:12:00Z","id":"q1","source":"planner","title":"How should we ship 2.5?"}
```

When the user sets a due date, `action` is `due` and `answer` is the date. When they clear it, `answer` is left out:

```json
{"action":"due","answer":"2026-11-20","at":"2026-11-10T15:14:00Z","id":"p1","source":"planner","title":"Book the venue"}
```

When the user adds an item, `action` is `added`. `section` is there when the user picked or typed one:

```json
{"action":"added","at":"2026-12-17T17:00:00Z","id":"u-3f9a1c2e","section":"Bugs","source":"planner","title":"Crash when the window closes"}
```

`Content-Type` is `application/json`, and every request includes `X-NuncAge-Signature: t=<unix>,v1=<hex HMAC-SHA256 of t.body>` signed with `.nuncage/webhook-signing-secret`. When the source has a Bearer token in Settings (`.nuncage/webhook-tokens.json`) or a legacy `notify_token` in `sources.csv`, the request also includes `Authorization: Bearer <token>`. `action` is `done`, `undone`, `due`, or `added`. `answer_type` is `option` or `other`. Ordinary items omit `answer` and `answer_type`. Delivery is at-least-once: the app keeps a queue under `.nuncage/` and retries with backoff if the POST fails. Treat `(source, id, at)` as the event. On a notify, update your CSV (`status`, and `done_at` when the action is `done`) and rewrite the file. For a question, also read `answer` and `answer_type`; that answer is final. For `due`, set that row's `due` to `answer`, or empty it when there is no `answer`, and rewrite the file. For `added`, add the item to your CSV with the same `id`, as described under `added.csv`, and rewrite the file.

## Icons

An icon value is either:

- a path relative to the data folder, for a PNG, JPEG, HEIC, or ICNS file, such as `icons/intellego.png`
- an SF Symbol, written `sf:` plus the symbol name, such as `sf:dollarsign.circle.fill`

The path must stay inside the data folder. A path that starts with `/` or `~`, or that contains `..`, is ignored. A symlink that points outside the folder is ignored. A missing file, a file that is not one of those image types, or an unknown SF Symbol is ignored. The app shows no icon and does not warn.

Use the same picture for the same kind of work. `icons/` is the shared place for brand marks such as `icons/github.png` and `icons/quickbooks.png`.

## sections/<source>.csv

Optional. One file per source, named like the source id: `sections/planner.csv` for source `planner`. It is not a to-do list.

```csv
section,icon,color
Reading,sf:book.fill,#1D4ED8
Admin,icons/receipts.png,#0F766E
```

| Column | Required | Meaning |
| --- | --- | --- |
| `section` | yes | The same section name used in `todos/<source>.csv`. The last row wins if a name is repeated. An empty name styles the General group. |
| `icon` | no | Icon for the section header. Same rules as above. |
| `color` | no | `#RRGGBB`. Tints an SF Symbol and the section card on the dashboard. Anything else is ignored. |

Unknown columns are ignored. A missing file is fine. A file that cannot be read, or that has no `section` column, is reported with the other file warnings. A bad icon or a bad color on an otherwise valid row is ignored.

## summaries/<source>.csv

Optional. One file per source, named like the source id: `summaries/planner.csv` for source `planner`. The agent rewrites the whole file and keeps only rows from the last 24 hours. The dashboard shows those rows in an Agent summary card at the top, above the source cards. The card is hidden when no row is in that window. Reading the summary is free.

RFC 4180, with the same quoting rules as `todos/<source>.csv`. Unknown columns are ignored. The last row wins when an id is repeated. A row missing `id`, `title`, or a readable `at` is skipped.

| Column | Required | Meaning |
| --- | --- | --- |
| `id` | yes | Unique within this file. |
| `title` | yes | One short line. Inline Markdown links are shown as links. |
| `at` | yes | When it happened. ISO 8601, the same forms as `done_at`. |
| `note` | no | Optional second line under the title. Keep it to two short lines. |
| `link` | no | Optional `http` or `https` URL. The app opens it from the row. |
| `icon` | no | Optional icon on the row. Same rules as an item icon. |

A row is shown when `at` is within the last 24 hours of the current time. A time a little ahead of now is still shown. Rows are grouped by source. The source name and icon come from `sources.csv`. Sources follow that file, then any other source name alphabetically. A source with nothing in the window is left out. Within a source, the newest `at` comes first. The row is read-only: there is no checkbox, due date, or tick. A Link button shows when `link` is an `http` or `https` URL. A Details button shows when the details file below exists.

News the user would want at a glance belongs here. A number that matters can be a short row, with the table in the details file. Anything that needs the user to decide, approve, answer, or do belongs in `todos/<source>.csv`.

## summary-details/<source>/<id>.md

Optional longer Markdown for one summary row. `<source>` and `<id>` match the summary CSV. The file name is the contract. There is no details column in the CSV.

The app shows a Details control on that row when the file exists. Opening it renders the Markdown in the same window as to-do details, with Copy and Open in editor. The app does not write these files.

`<source>` and `<id>` must be a single path component: no slashes, no `..`, and no leading dot. The app ignores a path that would leave `summary-details/<source>/`. These files live under `summary-details/`, separate from `details/`.

## dashboard/<source>.md

Optional. The app still reads this file and shows it inside that source's card, above the section cards, so an old note keeps working. The morning briefing belongs in `summaries/<source>.csv`. Items are grouped by `section` in file order. The order of those sections follows the file until the user reorders them in the app; the saved order then wins.

The renderer understands:

- Headings (`#` through `######`, with a space after the hashes)
- Paragraphs, including `**bold**` and `*italics*`
- Bullet lists (`-`, `*`) and numbered lists (`1.` or `1)`)
- Tables (a header row, a `| --- |` delimiter, then body rows), drawn as a grid. A column whose body cells all start with `+`, `−`, `-`, or `$` is right-aligned.
- Money amounts are colored, in table cells and in other dashboard text. A leading minus is red (`−$39.88`, `-$10.00`, `-€5`). The minus can be `-` or `−`. A leading `+` is green (`+$37.57`, `+$4.99`), and after a sign the currency symbol is optional. Money without a sign counts as positive and is green too: a currency symbol before the digits (`$1,789`, `$27.07`, `€12`) or a currency code after them (`1,234.50 USD`). A plain number (`2.4`, `3 open`), a percentage (`9.6%`), a date (`2026-11-12`), a range (`1.3–2.5 s`, `$10–$20`), an amount in parentheses (`($130.26)`), and a trailing plus (`Lv 20+`) stay the normal color. Write a minus for money going out. Bold and other inline formatting still apply.
- Block quotes (`>`), drawn as a callout
- Images, `![alt](relative/path.png)` or `![alt](<relative/path with spaces.png>)`. The path uses the same rules as an icon and is relative to the data folder. The picture is limited to a modest width. A path that escapes the folder is not loaded.
- A card row, drawn side by side. A line that trims to exactly `::: cards` opens the row. A line that trims to exactly `:::` closes it. If the closing line is missing, the row runs to the end of the file. Inside the row, each `###` heading starts a card. The heading text is the title. An optional `{icon}` at the end of the title uses the same values as a section icon (`sf:name` or a relative image path in the data folder). An invalid icon is ignored and left off the title. Text before the first `###` is a card with no title. The card body uses the same blocks as the rest of the file: paragraphs, lists, tables, quotes, and images. A row does not nest. A `::: cards` line inside a row is plain text. Fenced code wins: a `::: cards` or `:::` line inside a fenced code block does not open or close a row, and a `###` line inside a fence does not start a card. The app lays cards out three to a row, all the same width and height, on a gray background. A fourth card starts a new row. Use about 3 table rows in a card. Several rows are fine.
- A line of `---`, `***`, or `___` is a break and is not shown

```
::: cards
### Grok Bot usage {sf:gauge.with.dots.needle.33percent}
**9.6%** of the weekly limit used

Resets **Wed, Nov 18**

### Personal checking {sf:building.columns.fill}
**$1,234.56** available

| Date | Description | Amount |
| --- | --- | --- |
| Nov 10 | Grocery store | −$42.10 |
:::
```

Fenced code is shown as plain text. List items are one line each. Inline Markdown (links, bold, italics) is rendered inside those blocks.

The morning briefing belongs in `summaries/<source>.csv`, with a longer table in `summary-details/<source>/<id>.md` when the numbers need room. This dashboard file is still read. When a note stays here, keep it short.

## details/<source>/<id>.md

Optional Markdown for a single to-do item. `<source>` is the base name of that item's todos CSV (`todos/grok-bot.csv` is source `grok-bot`). `<id>` is the item's `id`. The file name is the contract. There is no `details` column in the CSV.

The app shows a Details control on that item in the dashboard and the menu when the file exists. Opening it renders the Markdown. Copy copies the raw text. Open in editor opens the file in the default app for `.md`. Agents write these files, except that the app writes `details/<source>/<id>.md` when the user adds an item with details.

`<source>` and `<id>` must be a single path component: no slashes, no `..`, and no leading dot. The app ignores a path that would leave `details/<source>/`.

## What the user sees

Row order is the priority order. Put overdue items and items due today first, then items that are blocking an agent or a person, then items with `priority` 1 and items whose `due` date is near, then quick wins, then the rest. Re-sort whenever you rewrite the file. The app does not sort the menu by due date or `priority`.

Sections start in the order they first appear in the file. The user can drag them on the dashboard. The app saves that order under `.nuncage/section-order.json` and uses it for the dashboard and the menu. The saved order wins over the file. A section that is not in the saved order yet is added at the end, in the file's order. A section that no longer exists is dropped from the saved order. Rewriting the CSV or Markdown does not reset it.

The menu is a normal menu. It grows with its contents. Each source is a disabled header, with its icon when it has one. Under that, each section is a header, with its icon when it has one. Sections follow the saved order when the user has one, and otherwise the file. The menu shows the first N open items of each section, in file order. N is 3, 5, 10, or all of them. The default is 5. Ticking an item takes it off that section's list, and the next open row from the same section takes its place. The menu-bar count is the number of open items that are overdue or due today.

The dashboard leads with an Agent summary card when a summary row falls in the last 24 hours. Rows are grouped by source, using the name and icon from `sources.csv`, in the usual source order. The newest row in a source is first. A source with nothing in the window is left out. The card is hidden when the window is empty. Summary rows are read-only.

The dashboard shows every open item from every source, and completed items for the chosen range. Each source is a card. Each section is a card with its icon, its color, and a count of open and done items. Section cards sit three to a row. Due dates and priority stay on the rows. An overdue date is orange. A date of today uses the accent. When `details/<source>/<id>.md` exists, that row also has a Details control that opens the Markdown. Items are grouped by `section` in file order. Section cards follow the saved order when the user has one. The default range is the current Monday–Sunday week, local time. Settings can keep completed items for the last 7 days, for 30 days, or always.

The dashboard has Hide empty lists, next to Show completed tasks. It starts off. When it is on, a section whose items are all done or canceled is left off the dashboard, and a source with nothing left is left off too. A canceled item counts as finished, the same as a done item. A dashboard note for a hidden source still shows. The menu hides finished sections the same way.

Sources follow `sources.csv`, then any other source name alphabetically.
