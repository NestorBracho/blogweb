Between September and November 2026 I built a CRM for a vacation and mid-term rental management company. It is in production, the rest of the team keeps evolving it, and it has more than 2,000 automated tests. The first five epics, 19 stories, were implemented in two weeks with AI agents. Before that came a month of specification. This post covers what I wrote, what the agents did and what the review caught.

## The problem

The company opened a mid-term rental line sourced through Idealista, handled by a team of six sales agents. An agent with several open inquiries had no shared view of what was pending, what had been sent or what was waiting on a reply. Idealista listings and the properties in the management system were not connected, so suggesting a flat meant cross-checking both by hand.

The CRM had to live inside the management system that already existed, not next to it.

## A month of specification before the first line of code

Before writing any code I wrote the product with the BMAD method: PRD, architecture, epics and one spec per story. It took a month, twice as long as implementing the first epics later did. Everything lives in the repository next to the code, so whoever comes later, person or agent, knows what was decided and why.

An example: the story that turns Idealista inquiries into leads. Inquiries arrive by email, and the spec said:

- **What to build:** a single entry point for creating leads from Idealista, fed in this story by inbound email. Email, the CSV import that would come later and any future API all go through the same place.
- **What happens in each case:** a table with every situation and its outcome. Complete inquiry: lead created, unassigned, in the first pipeline stage. No name, or neither phone nor email: nothing is created and it is logged. Invalid notification signature: rejected before anything is read.
- **What this story does not do:** neither the unassigned-leads queue nor the CSV import, which are stories of their own.
- **When to stop and ask:** if the email format doesn't let a required field be located with confidence, the agent stops and asks instead of guessing.

With that, the agent works against something concrete, and the review has something to compare against.

## The pace

I work with [Claude Code](https://code.claude.com/docs/en/overview) and the [BMAD method](https://github.com/bmad-code-org/BMAD-METHOD). One agent plans, another implements and another reviews, each with its own instructions and only the context it needs: subagents, custom commands, instruction files and MCP servers.

The pace was one story a day, from spec to merge, with two or three in parallel now and then.

## What the review caught

I approve every plan before it runs and read every change before it is merged. On top of that, every story goes through four automated reviewers: one that reads the change with no context, one that hunts for edge cases, one that looks for what the tests don't cover and one that checks the code against the spec. The review found three kinds of problems.

- **Code.** On the Idealista story the review left 17 fixes. Two examples: when the phone was missing, the code could store the listing number as the customer's phone; and a full stop right after an email address made the whole inquiry get lost.
- **Design.** The rules for tolerating imperfect data lived inside the email reader. The review flagged it and we moved them to the shared entry point, so the CSV import would inherit them.
- **Requirements.** The Idealista email format had been assumed, because there was no real sample email. The review marked it as a blocker before going to production, and it was right: with the first real emails, no inquiry created a lead. The reader was rebuilt from a real email, and the next Idealista inquiry arrived on its own as a lead in production.

That last one is the one I care about most. No test would have caught it, because the tests were written against the assumed format. It was caught by a review that compared what was built with what was actually known.

## Verification

The module has more than 2,000 automated tests, and continuous integration runs on PostgreSQL in GitHub Actions on every change. If something fails, it is not merged.

## What was built

- A pipeline configurable per company, with personal and team boards, drag and drop, filters and KPIs.
- Inquiries that arrive by email from Idealista become leads with no manual step.
- Idealista listings are synced and reconciled with the real inventory, with deduplication and manual review of doubtful matches.
- WhatsApp conversations from the lead's record: templates, sending, inbound replies and delivery status.
- When a mid-term lead is won, the reservation is created in the management system, with no double entry.
- GDPR and marketing consent on every lead: no message goes out without it.

Stack: Python, Django, PostgreSQL, Django REST Framework, Jinja2, HTMX, WhatsApp Business API, OpenAI API, GitHub Actions and AWS.

## If you want to do the same

The full method is on [How I work](/en/how-i-work/) and the case with every detail on [CRM for mid-term rentals, from spec to production](/en/cases/mid-term-rental-crm/). If you have a product you want to add something like this to, or you want your team to work with agents under specification and review, [let's talk](/en/contact/).
