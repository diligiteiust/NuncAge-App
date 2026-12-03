# Nunc Age

Your AI agents do a lot of work for you, mostly on their own, so you can focus on other things. But some tasks still need you: approving an agent's work, choosing between proposed solutions, reviewing research, checking screenshots. That list grows fast, and it's hard to keep track of.

![The dashboard, with info cards in one row](docs/screenshots/nuncage_dashboard.jpg)

![The menu-bar list](docs/screenshots/nuncage_menu.jpg)

Nunc Age collects those tasks from all your agents into one to-do list in your Mac's menu bar. When you tick an item, the agent that asked for it is told it's done.

The menu is a regular macOS menu that grows with its contents. Each agent is a header, then each section, with icons when the agent provided them. The menu shows the first few open items of each section, in the order the agent wrote them (5 per section by default; Settings can show 3, 10, or all). When you tick one, the next open item from that section takes its place, and the menu stays open. The dashboard shows every open item in source and section cards, plus items completed this week (or longer, if Settings says so).

This public repository is for [issues](https://github.com/diligiteiust/NuncAge-App/issues), documentation, and the agent skills. The app source is private.

## Install the skills

There are three skills:

- **nunc-age** — how an agent talks to the app (the folder, the CSV and Markdown files, and tick notifications)
- **nunc-age-starter** — a sample dashboard and a few common lists. From Nunc Age 2.6, the app writes these into an empty folder on first launch
- **meal-and-grocery-planner** — a weekly meal menu and grocery list that fits a budget. On first load it walks a non-technical user through tap-to-choose setup. If Nunc Age is in use, it can put today's shopping list in a dated to-do section and today's meals in the agent summary.

### From the app

In Nunc Age 1.1 or later, open Settings and use **Install for agents on this Mac**. That copies the nunc-age and nunc-age-starter skills into the skill folders of the agents it finds (Cursor, Claude Code, Codex, and the shared `~/.agents/skills` folder). Use **Save a zip** if you need to upload those two skills to Claude on the web.

This repository does not contain the app's install logic. Those buttons copy nunc-age and nunc-age-starter. Copy meal-and-grocery-planner from `skills/meal-and-grocery-planner`, or install it with the command below, until a future app version includes it.

### Grok Bot

Grok Bot runs on its own computer, so nothing is copied onto your Mac for it. In Nunc Age 1.3 or later, Settings has a **Copy prompt** button for Grok Bot. Paste that prompt into a Grok Bot chat. It asks Grok Bot to install the nunc-age and nunc-age-starter skills from this repository, connect to your Nunc Age data folder, and create your first list. That prompt does not install meal-and-grocery-planner. Copy it from `skills/meal-and-grocery-planner`, or install it with the command below, until a future app version includes it.

### From this repository

```sh
npx skills add diligiteiust/NuncAge-App -g
```

That installs the skills in this repository for your user account, in every supported agent the installer knows about. The installer scans `skills/`, so this includes meal-and-grocery-planner along with nunc-age and nunc-age-starter. You can also clone this repository and copy `skills/nunc-age`, `skills/nunc-age-starter`, and `skills/meal-and-grocery-planner` into your agent's skills folder yourself.

## File format

The contract the app reads is [skills/nunc-age/references/FORMAT.md](skills/nunc-age/references/FORMAT.md). The default data folder is `~/NuncAge`. Lists live in `todos/`, optional section icons and colors in `sections/`, pictures in `icons/`, and a short Markdown note in `dashboard/`. From Nunc Age 1.4, a to-do, a section, or a source can have an icon: a file under `icons/` or an `sf:` SF Symbol. From Nunc Age 1.8, a dashboard note can lay a few facts side by side in a `::: cards` row: each `###` heading is a card, with an optional `{icon}`. From Nunc Age 2.5, a to-do row can have `options` and `allow_other` so the user can answer a question; the answer is final, and is sent on the notify POST and stored on `ticks.csv`. From Nunc Age 2.6, an empty data folder gets the starter sample lists on first launch, including one question item. Existing files are left alone, and the samples are written only once.

## Support

Please [open an issue](https://github.com/diligiteiust/NuncAge-App/issues) for bugs, questions, and feature requests.
