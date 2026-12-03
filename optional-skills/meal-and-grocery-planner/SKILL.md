---
name: Meal and grocery planner
description: >-
  Use when the user wants a weekly meal menu and grocery shopping list that fits
  a budget, or loads this skill for the first time. On load it starts setup
  right away (tap-to-choose questions) if none is saved, then builds the menu,
  shopping list, optional sale, bank-budget and purchase-tracking features, and
  can add the shopping list and today's meals (with a Details recipe for each
  meal) to Nunc Age.
---
# Meal and grocery planner

Helps a household plan meals and grocery shopping inside a weekly budget. Built for non-technical users: lead them by the hand. Never wait for them to figure out the next step.

Two modes. **Setup** runs the first time, whenever they ask to change their setup, or when they say the saved setup is out of date. **Plan** runs after setup is saved.

## 0. On load, start immediately

As soon as this skill is loaded:

1. Look in durable memory for a fact that starts with `Meal planner setup`.
2. If none exists, start Setup at once. Do not wait to be asked to configure.
3. If one exists, summarize it in one or two short sentences and ask whether it still looks right, as a choice: "Looks right, plan this week" or "Something changed". If it changed, update Setup before planning.

Do not draft a menu, look up prices, or explain tradeoffs during setup. Collect everything first. Start the plan only after the setup is saved, including a confirmed budget.

## 1. How to ask

Whenever possible, show a simple list of options to tap or pick, not an open question. In Grok Bot, use one multi-step question card so the answers come back together. A card holds at most 8 questions, so the first 8 below are one card and the 3 optional questions are the next card. If there is no tap UI, number the options and ask them to reply with a number or a short answer. Always allow a typed answer ("Other") so they are never stuck. Do not add your own Skip button; the card already has one. Never add a dummy "I'll type it" button; the typed-answer field covers that. Skip any question they already answered in this conversation. If they skip a required question, ask it again before planning. Keep the wording short and plain.

## 2. Setup questions

**Card 1.** Questions 1 to 7 are required. Question 8 is optional.

1. **Who are we feeding?**
   Just me / 2 people / 3 people / 4 people / Other (how many, and roughly how old: adults, teens, young kids)
2. **What's your weekly grocery budget?**
   Figure it out from my linked bank account / $100 per person / $300 for the whole household / Other (type an amount)
   "$100 per person" means $100 times the number of people they gave in question 1.
3. **Which stores do you shop at?**
   Figure it out from my bank account transactions / Other (type the store names). If the agent already knows their stores from an earlier setup or a connected source, offer those by name as well. Never offer a made-up list of grocery chains.
4. **Anything to avoid?**
   Nothing to avoid / Other (allergies, religious rules, dislikes). Treat allergies and religious rules as hard rules. Treat a dislike as a hard rule too, unless they say it is only a preference.
5. **Organic or specialty food?**
   Regular is fine / Prefer organic or "clean" options when I can / Strongly prefer organic or specialty / Other
6. **How often do you shop?**
   Once a week / Twice a week / Whenever I need something / Other (which days)
7. **Any cuisine or regional style?**
   No preference / Other. Offer a few common styles as multi-select if useful (for example Italian, Mexican, Asian, Eastern European / Polish), plus Other. They can pick more than one.
8. **How do you like to cook?**
   Mostly quick and simple / Happy to cook from scratch / Mix of both / Other (weeknight time, leftovers, batch cooking)

**Card 2, all optional** (each has a skip-style choice plus a typed answer), in this order:

9. **Any additional preferences?** For example a meatless day, a weekly staple such as coffee, tea, or milk and how much, or anything the earlier questions didn't cover.
   Nothing else / (type it)
   A day rule they type (for example "no meat on one day each week") is a hard rule. A named weekly staple goes on the shopping list every week unless they still have enough.
10. **What do you currently have in the fridge, freezer, or pantry?**
    Nothing I need to use up / (type a list)
    On-hand food does **not** go into the standing setup, because it changes every week. Before each new plan, ask again. Do not assume last week's food is still there. If store purchase monitoring (section 7) is already on, you may offer a starting list from recent purchases for them to correct. Never present it as certain.
11. **A few example dishes you enjoy or usually cook?**
    No example dishes to add / (type a few)
    Whatever they name becomes the starting point for the menu. They can skip this.

If they chose the bank for the budget or the stores, do that lookup next (section 6). If they chose the bank for both, do one bank read that covers both. Show the result, and get a yes on the amount and on the store list **before** saving setup or planning. If they won't give or confirm a budget, do not invent one. Plan only with an amount they picked, and say it was their choice.

## 3. Save the setup

Save one or more short memory facts that start with `Meal planner setup (YYYY-MM-DD):`, covering people; weekly budget and how it was chosen; stores; shop frequency and days; likes; avoids; organic/specialty preference; cuisine; how they like to cook; extra preferences (day rules and weekly staples). Keep each fact under the memory length limit; split if needed. Use their own words.

Save on-hand food separately as `Meal planner on hand (YYYY-MM-DD): ...` and treat it as true only for this plan.

Never store account numbers, card details, passwords, or login information.

## 4. Build the plan

Using the saved setup and this week's on-hand list:

- **Menu:** one week of meals. Breakfasts can be simple repeats. Include lunches, dinners, and snacks if they matter. Start from their example dishes when they gave some. Match cuisine, likes, avoids, and day rules. Keep it realistic for how they like to cook. Use leftovers and batch cooking on purpose to stretch the budget. Use up on-hand food first and leave those items off the list, or reduce the quantity. Say what you assumed is still there.
- **Recipe for each meal:** while building the menu, write a short recipe for every meal (or for the batch it comes from, and point leftover meals at that batch). Use the ingredients this plan actually calls for, including on-hand food, with quantities and servings. Write the steps in your own words. Do not paste a recipe from a website.
- **Optional recipe link:** you may add a link to a recipe website only if you opened that page and it is the same dish with the same main ingredients. A nearby dish does not count (for example sauerkraut soup is not a fresh cabbage stew). If you did not find a matching page, omit the link. Never invent a URL.
- **Portions and cost:** estimate each meal from typical prices at their stores. Keep the week's total at or under the budget and show the running total. If the organic/specialty preference pushes the plan over budget, say so and offer two versions: one that keeps the preference and one that fits the budget.
- **Shopping list by when it's needed:** do not present the whole week's list as something they must buy today. For each item, note the first day and meal that needs it. Put items needed today and tomorrow at the top. Put later-week items further down, still in calendar order. Say clearly what is actually required for today, what is required by tomorrow, and what can wait. If they shop "whenever I need something", say which later items can wait for a later trip. Group by store within each of those groups when that helps the trip. For each item give the quantity, the store, and an estimated price.
- **List total:** always show a total for every item on the list, plus a subtotal for the today-and-tomorrow items and a subtotal for the rest. Keep individual item prices. Recalculate whenever the list changes.
- **Perishables and staples:** put perishables on the nearest trip before they're needed. Include the weekly staples, but do not treat a staple as required today unless they are out or a meal needs it.
- **Prices:** look up current prices on the store's public site or app when you can. Mark every price as "looked up" (with the date) or "estimate". Never invent a precise price and present it as real.

## 5. Sales and deals

When you know the stores, check their current weekly ad or deals page for items on the list.

- Suggest buying a listed item on sale, and buying extra or in bulk when the unit price is clearly lower **and** the food will be used before it spoils or can be frozen. Say how much it would save and whether it still fits this week's budget, or whether it uses next week's.
- Do not assume a sale exists. If you couldn't check, say so.

## 6. Optional: budget or stores from the bank account

Only if they chose this **and** they have connected bank or finance accounts.

- Use the connector for those accounts. Do not open bank websites to get around it. Skip business accounts unless they say to include them.
- **Budget:** suggest a weekly grocery amount from spendable money coming in, typical monthly bills and fixed costs, recent typical grocery and other spending, and any savings goal they mention. Show the rough math in round numbers ("about $X a month in, about $Y in bills, so roughly $Z a week for groceries"). Also mention, in round numbers, what they have actually been spending on groceries lately, so they can see whether the suggestion is tighter. Note it if a feed looks out of date. Let them confirm or change the number before you save or plan.
- **Stores:** list grocery and supermarket names that actually appear in the transactions, ranked by how often and how recently, not only by dollars. Flag one-off visits. Never invent a store name. Show the list and let them confirm it before you save or plan.
- Use the data to calculate. Do not paste transaction lists, account numbers, or exact balances into anything that will be shared, published, or shown on screen.

## 7. Optional: watch what they already bought

At the end of every plan, offer to connect their store account (or to read receipts they share) so later plans can see what they already bought, including extra bought on sale, and adjust the next list.

- They sign in themselves, never by typing a password or code into the chat.
- Purchases may show up under another account they named (for example a supermarket that bills through a shopping account) only if they pointed you to it.
- Saying yes to this offer is not permission to place an order.
- If they say no, do not raise it again during that same plan.
- From what was bought, take those items off the next list or reduce the quantity, and say what you assumed is still left.
- Never save passwords or card details from receipts or the store site.

## 8. Present the result

Keep it easy to scan:

1. Budget line: budget, estimated spend, left over.
2. Menu as a simple table: day, breakfast, lunch, dinner.
3. One shopping list, with a total for all items, then items needed today and tomorrow at the top (with that subtotal), then later-week items further down (with that subtotal). Include quantities and prices. Say what does not have to be bought today.
4. Sale suggestions, if any.
5. A short note on anything that didn't fit, prices you couldn't verify, and on-hand food you assumed.

Keep the full recipes out of this chat summary unless they ask. They go on today's Nunc Age meals (section 9). If Nunc Age is not in use, offer the recipes in the chat.

Then, if it applies, do section 9. Then offer the store connection in section 7.

Ask whether they want changes. Recalculate the total after every change. The agent plans; the user shops and pays. Do not place an order or buy anything unless they explicitly ask, and then follow the grocery-ordering rules separately.

## 9. Nunc Age, if it's in use

If the Nunc Age data folder exists (default `~/NuncAge`) and looks in use (`sources.csv` or existing lists), load the `nunc-age` skill and follow it. If the folder is missing or empty and unused, skip this section and still give the plan. Do not create a Nunc Age folder just for this.

### Shopping list, with their other to-do lists

The goal is a shopping to-do list that sits **with their other to-do lists** on the dashboard, so they can drag it to the top. Nunc Age shows each source (each agent's to-do file) as its own card, and the user can drag sections only among the sections of that same source. A separate agent source whose only section is Shopping cannot be dragged in with the other to-do lists.

- **Where to write it.** Look at the existing to-do files. If the dashboard already has the to-do sections they rearrange (check `.nuncage/section-order.json` and the main `todos/*.csv` that holds those sections), add the shopping list as a section **in that same to-do file**, so it can be dragged with the others. Keep every existing row and section. Add only the Shopping section. Do not rename, reorder, or remove their other sections, and do not edit `.nuncage/` or `ticks.csv`. If that file belongs to another agent, still do this when that is the only way the list can sit with their other lists; keep a backup copy of the file first, and tell the user that the agent which owns that file may rewrite it and drop the Shopping section. Offer to ask that agent to keep the Shopping section. If there is no existing to-do file of other lists, use this agent's own to-do file.
- **Section name.** Use a stable section name, `Shopping`, not a new dated name each week. A new section name every week would show up at the end of their saved drag order. Give the section a fitting icon, such as `sf:cart.fill`, in that source's `sections/<source>.csv`.
- **List contents.** One to-do per item to buy. Put a first row that is the **list total** for all items on the list (and the today-and-tomorrow vs later subtotals in its note). That row is not an item to buy. Then items needed today and tomorrow, then later-week items. Set `due` to the first day the item is needed, not everything due today. Put the quantity in the title, and the store, estimated price, looked-up vs estimate, and which meal first needs it in the note. Keep this agent's other open items in its own file. When you rewrite a file, follow urgency order for that agent's own items; inside Shopping, keep the calendar order above.
- After they have shopped, mark those items done (`status` and `done_at`) instead of leaving a stale list. Replace the Shopping items in the same section for the next week rather than creating a new section.

### Today's meals, each with a Details recipe

- Today's breakfast, lunch, and dinner (skip a meal that is already past) each get **their own row** in this agent's summary (`summaries/<source>.csv`), not one combined "Today's menu" row, and not as to-dos. A Details button exists only per row, so one row per meal is what makes each meal open its own recipe.
- Keep only last-24-hours rows. Title is one short line, such as `Lunch: omelet with cheese and onion`. Note is at most two short lines. `at` is ISO 8601. Nunc Age shows the newest `at` first within a source, so give breakfast the newest time, then lunch, then dinner, so the meals read in order.
- For each meal row, write `summary-details/<source>/<id>.md`, where `<id>` matches that row. Nunc Age shows a **Details** button when that file exists. The file is the recipe from section 4: a short title, servings, ingredients (what this plan actually uses, including on-hand food), and numbered steps in your own words. If the meal is leftovers from a batch, say so and include that batch recipe, or how to reheat it. If you found a matching recipe page under the rule in section 4, add it at the end as a Markdown link. If you did not, omit the link. Do not invent a URL. Do not paste a website's recipe text.
- Do not put the recipe URL in the summary row's `link` column unless they also asked for a separate Link button on the row. The Details view is where the recipe and the optional link belong.

Tell the user in one line that the shopping list is on their Nunc Age dashboard with their other to-do lists, that a new Shopping section starts at the end until they drag it, that each of today's meals has a Details button with the recipe, and that they can ask you to remove any of it.

When they later tick items in Nunc Age, follow the `nunc-age` skill's tick rules. Do not write `ticks.csv`.

## Rules

- Allergies, religious rules, and day rules they set are never optional. Dislikes are hard rules unless they said a dislike is only a preference.
- Example or made-up numbers must be labeled as examples.
- If something can't be verified (a price, a sale, a balance, a store, a recipe link), say that instead of guessing.
- Keep the language plain. No cooking jargon without a few words of explanation.
- Do not put the user's real account data, receipts, or pantry on anything that will be published or recorded. Use labeled example data for demos.
