# Clio's owl: the experience

Status: reviewed by Nestor, 11 Dec 2026 (his answers are the decisions of section 14) · story 16.4 (FR84) · built
by stories 16.5, 16.6 and 16.8: sections 4 to 8, 9, 10, 11.3 (with the stand-ins until the new sprites exist), 12
and 13; story 16.7 adds the contextual entries (section 15)

This document specifies how the owl behaves before any of it is built. Stories 16.5 (the owl and the chat are one
character), 16.6 (the owl reacts to the visitor) and 16.8 (one earned intervention per visit) build from it; where
they disagree with it, this document wins until Nestor changes it.

Sources: `portfolio-assistant/docs/epics-clio-on-the-page.md` (16.4 to 16.8), `portfolio-assistant/docs/prd-clio-on-the-page.md`
(principles, decisions, FR84 to FR87, FR90, FR91, NFR27, NFR28), the owl as it is on `main` (`static/js/clio-owl.js`,
`static/js/clio-sprite.js`, `templates/lib/_clio_owl.html`, `.clio-owl` in `static/css/clio.css`,
`static/images/clio/clio-sprites.json`) and `clio-guide/imagen-de-clio.md` with the sprites in `clio-guide/sprite/`.

> **Where this file lives.** The epic asks for it "next to `home-design.md`", but `home-design.md` is in `docs/`, and
> the request for this story names `docs/design/`, where the two HTML references are. It is in `docs/design/`; the
> screenshots are in `docs/images/clio-owl/`.

## Contents

1. [Principles, as they apply to the owl](#1-principles-as-they-apply-to-the-owl)
2. [What there is today](#2-what-there-is-today)
3. [Measurements](#3-measurements)
4. [Where she sits: rail and fixed perch](#4-where-she-sits-rail-and-fixed-perch)
5. [States](#5-states)
6. [The collision rule](#6-the-collision-rule)
7. [Clicks, keyboard, the `> ask` label and the tooltip](#7-clicks-keyboard-the--ask-label-and-the-tooltip)
8. [Where the panel opens](#8-where-the-panel-opens)
9. [Unasked messages: the return welcome and the whisper](#9-unasked-messages-the-return-welcome-and-the-whisper)
10. [Phones, reduced motion and "Send Clio to sleep"](#10-phones-reduced-motion-and-send-clio-to-sleep)
11. [New sprites](#11-new-sprites)
12. [What the chat tells the owl](#12-what-the-chat-tells-the-owl)
13. [How 16.5, 16.6 and 16.8 check it](#13-how-165-166-and-168-check-it)
14. [Decisions (Nestor, 11 Dec 2026)](#14-decisions-nestor-11-dec-2026)
15. [Contextual entries: asking about what is read (16.7)](#15-contextual-entries-asking-about-what-is-read-167)

## 1. Principles, as they apply to the owl

From the PRD's seven principles, the four that decide the owl's behaviour:

- **The owl is Clio.** There is one Clio element per page. The "Ask Clio" launcher goes; the panel comes out of the
  owl and goes back into her.
- **Presence before conversation.** She reacts with pose and frames, never with text, except when the visitor asks or
  when she has earned one intervention in the visit (section 9).
- **Never in the way.** Never over a button, a link or the text being read. When there is no room, she stays where
  she is, or steps out of view; she never squeezes in.
- **Respect by default.** Reduced motion means frames only; phones get a small owl that does not follow the page; the
  visitor can send her to sleep for the session.

And the site's own rule (`home-design.md` §1): terminal, sober, square corners, no shadows. The owl is the only thing
on the site that moves, so every movement is short and has a cause the visitor made.

## 2. What there is today

On `main` (after Epic 15):

- `_clio_owl.html` renders one `<button class="clio-sprite clio-owl" data-clio-owl>` with a 48×64 cell of
  `clio-atlas.png`, `position: fixed` on the left edge, `z-index: 800`, at scale 1 and at scale 2 from 1024 px.
- Perches are CSS positions picked by `data-perch`: `low` (bottom left, the default), `high` (left, under the header,
  measured by JS), `widget` (above the launcher) and `away` (off screen, top right, for `vuelo-farol` when Clio takes
  the visitor to another page). A flight is a 0.6 s CSS transition of `top` and `left` while `vuelo` plays.
- Clicks: the first opens the chat with the `owl-first-click` trigger; the next ones run cycles of three clicks
  (A: a balloon with `owl-cycle-n`, B: animation `ciclo{n}`, C: fly to the other perch) for n = 1 to 4; cycle 5 moves
  her into the widget for good.
- Thirteen frames exist: `posada`, `ahuecada`, `ala`, `ladeada`, `espaldas`, `hombro`, `disquete`, three `vuelo-*` and
  three `farol-*`. Animations: `posada`, `ciclo1` to `ciclo4`, `vuelo`, `vuelo-farol`, `tu-ficha`.
- `clio-sprite.js` already honours reduced motion: a looping animation shows its first frame, any other its last.

What is wrong with it, from the PRD: two Clio elements in opposite corners, the owl covering calls to action (the
phone screenshot in section 3 shows her over a case card's title), an owl that never reacts, and balloons by her that
land over the page.

## 3. Measurements

Measured on 11 December 2026 on the live site (same layouts as `main`), Chrome, with a 15 px scrollbar. All widths
below are the **page width without the scrollbar** (`document.documentElement.clientWidth`); add the scrollbar
(about 15 px on Windows, 0 with overlay scrollbars) for the window width.

### 3.1 The column every layout shares

Every page, the error pages included, puts its content in the same `.container`: `max-width: 1200px`, centred, with
`padding: 0 32px` (20 px up to 576 px). The first text, link or box on the left of the content is at:

```
content_left = max(0, (W − 1200) / 2) + 32        (20 instead of 32 when W ≤ 576)
```

| Page (measured at W = 1905) | Content box | Leftmost content | Notes |
| --- | --- | --- | --- |
| Home `/en/` | 353–1553 | 385 | Full 1136 px column: hero, case cards, sections |
| Case `/en/cases/local-development-portal/` | 353–1553 | 385 | Labels 385–697, block content 761–1521 (760 max) |
| Blog `/en/blog/` | 353–1553 | 385 | Head and post cards span the column |
| Post `/en/post/sqlite-in-production-with-django` | 353–1553 | 385 | Prose **385–1145**: 760 px, **left-aligned** |
| CV `/en/cv/` | 353–1553 | 385 | `.page__inner` 385–1185: 800 px, left-aligned |
| 404 `/en/no-such-page-xyz/` | 360–1560 (W = 1920, no scroll) | 392 | Text 392–1040, scene 1088–1528. No owl: the scene is her |

**Correction to the brief.** The brief read "blog posts are 760 px and leave room". They do, but on the **right**: the
prose column is left-aligned inside the 1200 px container, so a post's left margin is exactly the home page's. The
760 px column leaves a right gutter of `content_width − 760` (376 px from W ≥ 1264); the CV leaves 336 px. It is not
used (section 14).

### 3.2 What the owl needs

The owl's cell is 48×64 px at scale 1 and 96×128 at scale 2. The rail puts her `16 px` from the viewport's edge and
wants `16 px` between her and the content:

```
rail fits at scale s  ⇔  content_left ≥ 16 + 48·s + 16
scale 2: content_left ≥ 128  ⇔  W ≥ 1392
scale 1: content_left ≥  80  ⇔  W ≥ 1296
```

The brief's figures (about 1430 and 1330) took the owl as 112 px and kept her out of the container's padding; with
the padding counted as free space (nothing is drawn in it) the thresholds are 1392 and 1296. **The implementation
does not hard-code them**: it computes `content_left` from the container at load and on resize, so a change to the
container moves the thresholds with it.

| Common width (window) | W | `content_left` | Result |
| --- | --- | --- | --- |
| 1920 | 1905 | 385 | Rail, scale 2 |
| 1536 (a 1920 laptop at 125 %) | 1521 | 193 | Rail, scale 2 |
| 1440 | 1425 | 145 | Rail, scale 2 |
| 1366 | 1351 | 108 | Rail, scale 1 |
| 1280 | 1265 | 65 | Fixed perch, scale 1 |
| 1024 | 1009 | 32 | Fixed perch, scale 1 |
| 768 | 768 | 32 | Fixed perch, scale 1 |
| 375 (phone) | 375 | 20 | Phone perch, scale 1 |

Screenshots (magenta: the free left margin; green box: the owl fits; red box: it does not):

| | |
| --- | --- |
| ![1440: rail at scale 2](../images/clio-owl/rail-1440-home.jpg) | ![1366: rail at scale 1](../images/clio-owl/rail-1366-home-cases.jpg) |
| **1440, home:** 145 px of margin, the owl at scale 2 fits with room. | **1366, home's cases:** 108 px, only scale 1 fits. |
| ![1280: no rail on a post](../images/clio-owl/no-rail-1280-post.jpg) | ![375: the owl over a card today](../images/clio-owl/phone-375-home.jpg) |
| **1280, post:** 65 px, no rail; a fixed perch at the bottom left sits on the text. Green: the post's right gutter. | **375, home, today:** the owl at the bottom left covers a case card's title. |

### 3.3 Heights

The site header is static (85 px high at desktop widths, more when the navigation wraps) and scrolls away. The rail's
vertical bounds are therefore:

```
rail_top    = 16, or header_bottom + 12 while the header is in view
rail_bottom = viewport_height − 16 − cell_height·s
```

## 4. Where she sits: rail and fixed perch

### 4.1 Modes by width

| Mode | When | Scale | Where | Follows sections |
| --- | --- | --- | --- | --- |
| **Rail** | `content_left ≥ 128` (W ≥ 1392 today) | 2 | `left: 16px`, any height between `rail_top` and `rail_bottom` | Yes |
| **Rail, small** | `80 ≤ content_left < 128` (1296 ≤ W < 1392) | 1 | Same, at scale 1 | Yes |
| **Fixed perch** | `content_left < 80` and W > 576 | 1 | Bottom left: `left: 16px`, `bottom: 16px` | No |
| **Phone perch** | W ≤ 576, or a coarse pointer without hover | 1 | Bottom left: `left: 8px`, `bottom: 8px` | No |
| **None** | 404 and 500 pages; "Send Clio to sleep"; print | — | The scene, or nothing | — |

Scale 2 is no longer tied to `min-width: 1024px`: she is at scale 2 only on the wide rail, because at 1024 px a
96×128 owl on a fixed perch covers 64 px of the content column.

The mode is decided at load and again on resize (debounced 150 ms). Changing mode mid-visit moves her without a
flight: she disappears and appears at the new place, as with reduced motion.

### 4.2 Rail stops

On the rail she sits beside the section the visitor is reading. The sections are **stops**: elements the templates
mark with `data-clio-stop` (16.6 adds the attribute); where none are marked, the stops are `main > section` and the
`h2` of `main`.

| Layout | Stops |
| --- | --- |
| Home | `.hero`, `.clients`, `#cases` and each row of case cards in it, `#how-i-work`, `#services`, `#contact`, `#blog` |
| Case | `.case-hero`, `.case-facts`, each `.case-block` (4), `.case-services`, `.next-case`, the contact section |
| Blog | `.blog-head`, each row of post cards |
| Post | `.post-hero`, `.post-summary`, each `h2` of `.post__content`, the services block, the related posts |
| CV | `.page__head`, each `h2` |
| Other pages (how I work, about, contact, cases, privacy) | The generic rule |

How the rail works:

1. **Current stop.** When scrolling stops (`scrollend`, or 180 ms without a `scroll` event where it is missing), the
   current stop is the last one whose top is above the reading line, 35 % of the viewport's height from its top.
2. **Target.** Her top goes to the stop's top in the viewport, clamped to `[rail_top, rail_bottom]`: beside the
   heading when it is in view, at the top of the rail when the section began above it.
3. **Move only on a change.** She flies only when the current stop changes, and only if the target is at least 24 px
   from where she is. Scrolling within a section never moves her.
4. **Collisions** (section 6) can move the target or cancel the flight.

Measured on the home page at W = 1905, the stops are at 85 (hero), 900 (clients), 974 (cases, 2105 px tall), 3079
(how I work), 3793 (services), 4327 (contact) and 4675 (blog): seven sections, so a scroll from top to bottom gives
at least six flights, more with the case rows.

### 4.3 Fixed perch and phone perch

She sits in the bottom-left corner and does not follow sections. Content scrolls under her, so the collision rule
(section 6) runs while scrolling: when a button or a link passes under her she **ducks**: she slides down out of the
viewport (150 ms, or at once with reduced motion) and comes back up once the corner is clear. Text is not an obstacle
there, because the bottom of the screen is not where the visitor reads (section 6).

## 5. States

One base state, `posada`, and six reactions. Every reaction is silent, short and returns to `posada`. "Frames" name
the animations of `clio-sprites.json`; new ones are in section 11.

### 5.1 The states

| State | Triggered by | Lasts | Returns to | Frames |
| --- | --- | --- | --- | --- |
| **Posada** (base) | Load; the end of any reaction | Until the next event | — | `posada` (existing) |
| **1. Flies to another perch** | Rail: the current stop changes at a scroll stop (§4.2). Also: cycle C and cycle 5 (§7), opening and closing the panel (§8) | 250 ms + 0.5 ms per px, at most 700 ms; takeoff 90 ms and landing 120 ms included | Posada, at the new perch | New `despegue` → `vuelo` (existing, loop) → new `aterrizaje`. Hops under 160 px use the same sequence with one wing beat |
| **2. Looks toward** | The pointer rests 150 ms on a case card, a link or a call to action, or the keyboard focuses one (`a[href]`, `button`, `.case-card`, `[data-main-cta]`) | While it is hovered or focused, at most 3 s; back 300 ms after the pointer leaves | Posada | New `mira-derecha` when the element's centre is right of her centre, `mira-izquierda` otherwise; then `mira-vuelta` |
| **3. Tilts her head** | A case is read: on a case page, the same `.case-block` holds the reading line for 10 s without scrolling more than 100 px; on the home page, the same case card does. Once per block or card, at most once every 60 s | 1.6 s | Posada | `curiosa` = `posada` 200 ms, `ladeada` 1400 ms (existing frames, the `ciclo3` sequence) |
| **4. Sleeps** | 60 s without input (`pointermove`, `pointerdown`, `wheel`, `scroll`, `keydown`, `touchstart`), the panel closed, nothing in flight. A tab hidden for 60 s or more comes back with her asleep | Until the next input | Wakes, then posada | New `dormirse` (≈ 600 ms) → new `dormida` (loop). Waking: new `despertar` (≈ 450 ms) |
| **5. Thinks** | A question or trigger turn is sent (`clio:request`) | Until the answer or the error arrives | Writes; on an error, `curiosa` then posada | New `pensar` (loop) |
| **6. Writes in the log** | The answer is added to the log (`clio:answer`). There is no streaming: the answer appears whole, and she "writes" it as it lands | `clamp(80 ms × words, 1.2 s, 4 s)`; ends early if the visitor types, sends or closes the panel | Posada | New `escribir` (loop) |

Clicks also play the Epic 15 cycles (`ciclo1` to `ciclo4`); they are answers to the visitor, described in section 7.

### 5.2 Priority

Only one state at a time. An event that asks for a state of lower priority than the current one is ignored, not
queued; the one exception is the rail's flight, which is re-evaluated at the next scroll stop.

1. Hidden ("Send Clio to sleep", a full-screen panel on a phone, ducked)
2. Flying
3. Thinking, writing
4. A cycle (a click)
5. Looking, tilting
6. Sleeping
7. Posada

While the panel is open she does not follow the rail and does not sleep: she is in the conversation (section 8).

```mermaid
stateDiagram-v2
    [*] --> Posada
    Posada --> Flying: scroll stops in another section (rail)
    Flying --> Posada: lands

    Posada --> Looking: hover or focus on a case, link or CTA
    Looking --> Posada: leaves, or 3 s

    Posada --> Tilting: 10 s reading the same case
    Tilting --> Posada: 1.6 s

    Posada --> Sleeping: 60 s without input
    Sleeping --> Posada: any input (despertar)

    Posada --> Thinking: question or trigger sent
    Looking --> Thinking: question or trigger sent
    Sleeping --> Thinking: question or trigger sent
    Thinking --> Writing: answer shown
    Thinking --> Tilting: error
    Writing --> Posada: 1.2 to 4 s, or the visitor types

    Posada --> Hidden: Send Clio to sleep, or ducking
    Hidden --> Posada: the corner is clear (asleep: a new tab)
```

## 6. The collision rule

**Rule.** No part of the owl, her label, her tooltip or her balloons covers a clickable element, or text in the
centre of the view. If the place she would go is not free, she looks for a free place nearby; if there is none, she
stays where she was. If where she is stops being free (the page moved under her), she leaves: on the rail to the
nearest free place, else out of view (she steps off the left edge on the rail, ducks on a fixed perch) until a free
place appears.

**What counts as an obstacle.**

- Clickable: `a[href]`, `button`, `input`, `select`, `textarea`, `summary`, `label`, `[role=button]`,
  `[role=link]`, `[role=tab]`, `[tabindex]` other than `-1`, `[contenteditable]`, `[data-clio-avoid]`, anywhere in the
  viewport.
- Text in the centre of the view: the line boxes of text in `p`, `li`, `h1`–`h6`, `dt`, `dd`, `blockquote`, `pre`,
  `figcaption`, `td`, `th`, but only between 25 % and 75 % of the viewport's height. Text near the top and bottom
  edges is not being read.
- Clio's own panel, except the two spots on its top edge where she perches (section 8).
- Not obstacles: backgrounds, borders, empty padding, decorative bars, images that are not links.

**The owl's box.** The pose, not the whole cell: the top 41 rows (down to her feet) of the 48×64 cell at her scale,
plus 8 px all round. The lantern frames, used only in the page-to-page flight, are not tested.

**How it is detected.** At the moment of the check, with geometry, not with a cached map:

1. Sample the box on an 8 px grid (at scale 2, 14 × 8 points) with `document.elementsFromPoint`, skipping Clio's
   own elements.
2. A point is blocked if the first element under it is, or is inside, a clickable.
3. Inside the 25–75 % band, a point is also blocked if the element under it is a text block and the point falls in
   one of its line boxes (`Range.getClientRects()` over the block's text, computed once per block per check).
4. The box is free if no point is blocked.

**When it is checked.**

- Rail: at each scroll stop, before a flight (the target) and after it (where she landed); on resize; when the main
  column changes size (a `ResizeObserver` on `main`).
- Fixed and phone perch: also while scrolling, at most every 100 ms, since the content moves under her.
- Before a balloon, the tooltip or the label is shown, for their own boxes.

**The search.** From the target, try `target ± 8, ± 16, …` up to one owl height either way, nearest first, inside
`[rail_top, rail_bottom]`; the first free place wins. On a fixed perch there is only one place: free, or duck.

## 7. Clicks, keyboard, the `> ask` label and the tooltip

### 7.1 Clicks

| When | A click (or Enter or Space on the focused owl) |
| --- | --- |
| The first time on this page | Opens the panel (section 8) and sends the `owl-first-click` trigger turn. If Clio is busy or off, it only opens, and the next click is still the first, as today |
| Panel closed, after the first | Opens the panel. No trigger, no cycle |
| Panel open | Runs the next step of the Epic 15 cycles (story 15.6) |

With the panel open, the cycles work as in Epic 15, three clicks per cycle, with two changes: the phrase goes **into
the log**, as a Clio line from the catalog (no model call), not into a balloon; and the flight C is a hop between her
two spots on the panel.

| Cycle | Click A | Click B | Click C |
| --- | --- | --- | --- |
| 1 | `owl-cycle-1` in the log ("Yes?") | `ciclo1` (ahuecada) | Hops to the panel's other corner |
| 2 | `owl-cycle-2` ("That was a wing.") | `ciclo2` (ala) | Hops back |
| 3 | `owl-cycle-3` ("Checking if I'm alive? Technically, no.") | `ciclo3` (ladeada) | Hops |
| 4 | `owl-cycle-4` ("I'm turning around. With dignity."), and she shows `espaldas` | `ciclo4` (espaldas, hombro, espaldas) | Hops |
| 5 | `owl-cycle-5` ("Moving to another directory.") and she **flies off the panel to her page perch**: the current rail stop, or the fixed perch | — | — |

After cycle 5 she lives on the page for the rest of the page view: the panel no longer carries her, a click with the
panel open focuses the input, and a click with it closed opens it. A reload starts over. There is no launcher to fly
to: it is gone (FR85).

These lines answer something the visitor did, so they are not interventions (FR90) and need no "once per visit".

**Catalog label for `owl-cycle-5`** (16.5 rewrites it in `portfolio-assistant`; the phrases stay): "The visitor
clicked your owl again with the chat open (round 5 of 5) and you flew off the chat to a perch on the page, where you
stay".

### 7.2 Keyboard

- The owl is a `<button>` with an accessible name ("Clio, the archive's owl" / "Clio, la lechuza del archivo"), a
  visible focus ring (`2px solid var(--accent)`, offset 2 px, as today) and `aria-keyshortcuts="/ ?"` (both
  shortcuts, space-separated). The error pages' "Ask Clio" button announces the same.
- `/` or `?` anywhere opens the panel and focuses the input, unless the focus is in a field, a `contenteditable` or a
  modifier key is held. It is a first interaction, like a click, but it does not send `owl-first-click`. A key held
  down opens it once: its repeats (`event.repeat`) type nothing in the input.
- `Esc` closes the panel and returns the focus to the owl, which flies back to her perch (section 8). It does so from
  the panel, the owl or the page itself, never from a field outside the panel (a visitor typing in the contact form
  keeps the chat open and the focus where it is).
- **WCAG 2.1.4 (Character Key Shortcuts), resolved by story 16.6.** `/` and `?` are single-character shortcuts,
  active only outside fields. "Send Clio to sleep" (section 10.3) is the way to turn them off: while she sleeps, the
  keys are the page's again (nothing opens, nothing is typed), the owl and the error pages' buttons no longer announce
  them in `aria-keyshortcuts`, and it lasts until the tab closes.
- Everything in this document that responds to the pointer also responds to focus: looking toward a case or a CTA
  (state 2) follows keyboard focus too.

### 7.3 The `> ask` label (first visit)

- **What.** A static label, `> ask` (`> pregunta` on Spanish pages), Roboto Mono 12 px, `--muted`, the `>` in
  `--accent`. No border, no background, no animation.
- **Where.** Centred under her feet, inside the free bottom of her cell (rows 41–64: 48 px tall at scale 2, 24 px at
  scale 1), so it adds nothing to the space she takes. At scale 1 `> pregunta` (about 72 px) is wider than the cell;
  it may spill 12 px into the margin either side, which the rail's 16 px gaps allow. It moves, ducks and hides with
  her.
- **When.** From the owl's first appearance in a session until the first interaction: a click on the owl, `/` or `?`,
  or any other way of opening the chat. Gone at once, never back in that session.
- **First visit.** A visitor with "Remember me" on and a visit counter above 1 never sees it. Without memory, Clio
  keeps nothing between sessions, so every new session counts as a first visit; the "seen" mark lives in
  `sessionStorage`, which the tab takes with it.
- `aria-hidden="true"`: the button's name and the tooltip already say it.

### 7.4 The tooltip

- On hover after 400 ms and on keyboard focus at once; gone on leave, blur or `Esc` (except the `Esc` in the panel
  that closes it and gives her the focus). A flight hides it; where she lands, it shows again while she has the
  keyboard's focus, so after `Esc` closes the panel it is by her on her perch.
- Two short lines, so it fits in the narrowest rail (128 px): `ask Clio` / `press /` (`pregúntale` / `pulsa /`).
  Terminal style: `--bg`, a 1 px `--line` border, a 3 px accent border on the left like the balloons, Roboto Mono
  12 px, no shadow.
- Above the owl, left-aligned with her; below her if there is no room above. It is tested against the collision rule
  like everything else; on the narrowest rail it fits in the margin.
- It is the owl's `aria-describedby`, so a screen reader hears the shortcut.

## 8. Where the panel opens

The chat comes out of the owl: the panel opens beside her and she hops onto its top edge, where she stays while the
conversation lasts.

**Size.** 380 px wide as today; height `min(600px, 100dvh − 32px − 40·s px)`, which leaves room above the panel for
her body (her feet are at row 40 of the cell).

**Where, on screens wider than 480 px.** The first of these candidates that fits in the viewport and does not cover
the page's main call to action, if it is visible:

1. **Her side, bottom:** `left: 16px; bottom: 16px`. The panel rises from her corner.
2. **Her side, top:** `left: 16px; top: rail_top + 40·s`.
3. **The far side, bottom:** `right: 16px; bottom: 16px` (where the panel opens today).
4. **The far side, top.**

If none qualifies (a very short screen), candidate 3.

**The main call to action** is the element marked `data-main-cta` (16.5 adds it):

| Page | Main call to action |
| --- | --- |
| Home | The hero's "Let's work together" |
| Case, post, how I work, about, cases, blog | The contact section's button (`.cta`), when it is in view |
| CV | Its primary button (`.button--primary`) |
| Contact | The form's submit button |
| 404 and 500 | "Back to homepage" |

The header's "Contact" link is not the main CTA: the header scrolls away and is never under a panel at the bottom.

**While it is open.**

- She sits on the panel's top edge, at its left corner (8 px in from the panel's left), her feet on the border. Her
  hit box ends at her feet, so she never covers the panel's `> Clio · AI` label, `⋯` menu or close button.
- Her second spot is the right corner (8 px in from the right). The cycles hop between them (section 7).
- She thinks and writes there, beside the log.
- The panel does not follow the page. At each scroll stop the CTA test runs again; if the main CTA has scrolled under
  the panel, the panel moves to the next candidate at once (no animation) and she hops with it.

**Opening and closing.** Opening: the panel appears (no animation, as the site has none), and she hops from her perch
onto it (state 1; with reduced motion she disappears and appears there). Closing (the × button, `Esc`, or a navigation
by Clio): the panel goes, and she flies back to her perch: the current rail stop, re-evaluated, or the fixed perch.
After cycle 5 she stays on the page, and the panel opens by her without carrying her.

**Phones (480 px and less).** The panel takes the whole screen, as today; she is hidden while it is open, and the
log's own thinking indicator is all that shows. Closing brings her back to her perch at once.

**404 and 500.** There is no owl: the scene is Clio. The page's "Ask Clio" button opens the panel with candidate 3,
so the scene and the "Back to homepage" button stay in view.

## 9. Unasked messages: the return welcome and the whisper

A visit has at most one unasked message (FR90): the return welcome or the whisper, never both. A `sessionStorage`
mark (`clio-spoke`) records that one showed; after that, Clio says nothing unasked until the tab closes.

### 9.1 The return welcome (16.5)

The balloon Epic 15 showed by the launcher (`welcome-same-day`, `welcome-long-absence`, `welcome-visit-N`), now by the
owl. It needs "Remember me" (it is the visit counter that knows the visitor returned).

- **When.** Once per visit, 1.5 s after the owl lands on the first page of a returning visit, with the owl awake and
  the panel closed. If the visitor opens the panel first, it is not shown as a balloon: the returning-visitor trigger
  turn (Epic 15) says it inside the conversation, and it still counts as the visit's message.
- **Where, on the rail.** In the margin, above her if there is room, else below; as wide as the margin allows
  (`content_left − 32`, at most 320 px). Where the margin is narrower than 232 px (W below about 1600) the balloon may
  extend over the page, only where the collision rule allows (no clickable, no text in the central band); the search
  tries above and below her. With no free place, it waits for the next scroll stop with one, for at most 20 s, and is
  then dropped (dropped, it does not count as the visit's message).
- **Where, on a fixed perch.** Above her, left-aligned with her, with the same collision test.
- **Phones.** Never a balloon: the welcome is the first line of the log the next time the visitor opens the panel.
- **A panel left open.** When the panel was open in the tab and the new visit restores it open with the page, the
  conversation carries the welcome as if the visitor had opened it first: the returning-visitor turn (without taking
  the focus), or `memory-expired` as a line in the log; both wait for the catalog. It counts as the visit's message
  and never comes twice.
- **How long.** 8 s (`BALLOON_MS`, as today), held while hovered or focused.
- **How it closes.** Its × button, `Esc`, the 8 s, or a flight of the owl (the balloon never stays behind her). A
  click on its text opens the panel.
- **The owl meanwhile.** She plays `tu-ficha` (the floppy disk, "your record"), as Epic 15 decided for the welcome,
  and returns to `posada` when the balloon goes.

### 9.2 The whisper (16.8)

One line from the catalog, by the owl, without a model call, for a visitor who read a case to the end.

- **When.** All of: the visitor reached the end of a case (on a case page, the last `.case-block` has passed the
  reading line and the scroll has stopped; on the home page, the bottom of a case card has); no unasked message in
  this visit; not on a phone; not on a first visit before the visitor has scrolled; the panel closed; the owl awake and
  not flying. It shows 1.2 s after that scroll stop.
- **Where.** As the welcome (section 9.1): in the margin by the owl, else beside her where the collision rule allows;
  if there is no room, it is not shown, and does not count.
- **What it looks like.** One line, in terminal style: the balloon's border and accent bar, Roboto Mono, with a `>`
  prompt before the line and a × button. No question marks that demand an answer.
- **How long.** 6 s, held while hovered or focused.
- **How it closes.** Ignored for 6 s, closed with ×, or `Esc`: it goes, and Clio is silent unasked for the session.
  It never opens the panel on its own. A click on its text opens the panel with a trigger turn (16.8 names it, for
  example `case-read-whisper`), so Clio continues the thought in the conversation.
- **The owl meanwhile.** She looks toward the case she whispers about (`mira-derecha`), and returns to `posada` when
  the whisper goes.

## 10. Phones, reduced motion and "Send Clio to sleep"

### 10.1 Phones

W ≤ 576 px, or a touch screen without hover (`(hover: none) and (pointer: coarse)`) of any width:

- Scale 1 (48×64), the phone perch: `left: 8px; bottom: 8px`.
- She does not follow sections, never looks toward anything (there is no hover; focus still counts with a keyboard),
  and ducks under buttons and links as on the fixed perch.
- She tilts, sleeps, thinks and writes as everywhere; while the full-screen panel is open she is hidden.
- No whisper; the welcome waits for the panel (section 9.1).
- The `> ask` label shows, as on any first visit.

### 10.2 `prefers-reduced-motion`

Nothing moves across the screen; only frames change (NFR28).

- **No flights.** She does not follow the rail: she stays where she was placed at load (beside the stop that was
  current then, or on the fixed perch). Where a flight is the answer to the visitor (cycle C, cycle 5, opening and closing the panel, the
  page-to-page lantern), she disappears and appears at the new place, as today.
- **No loops.** A looping animation shows its first frame only, an ending one its last (as `clio-sprite.js` already
  does): thinking is one `pensar` frame, writing one `escribir` frame, sleeping one `dormida` frame.
- **Ducking** is a jump, not a slide.
- Looking, tilting and waking are single frame changes.

### 10.3 "Send Clio to sleep"

An item of the panel's `⋯` menu (16.2's menu), "Send Clio to sleep" / "Mandar a Clio a dormir", with one line under
it: "Until you close this tab" / "Hasta que cierres la pestaña" (Nestor, 11 Dec 2026: nothing wakes her in that tab).

- Choosing it closes the panel, she plays `dormirse` where she is (or not, with reduced motion) and is hidden for the
  session (`sessionStorage`, `clio-asleep`; without session storage, for that page only).
- While she is asleep: no owl, no label, no balloon, no whisper, no reaction, and no `/` or `?` shortcut (they are
  the page's keys again: section 7.2). The focus goes to the page's content.
- Nothing wakes her in that tab: no key, no element. A new tab or session brings her back. On the error pages, which
  have no owl, "Ask Clio" still opens the chat.
- It is not "Remember me": nothing goes to `localStorage`.

## 11. New sprites

For Nestor to pixel by hand in `clio-guide/sprite/`, with the same cell (48×64, the pose in the top 48 rows, feet at
y = 40), the same palette (`PAL` of `clio48.py`) and the posada's face, like the poses already drawn. Each one is a new
script (`clio48_<pose>.py`) that writes the PNG and its ×6 preview, and a line in `exportar.py`.

### 11.1 Frames

| # | Frame | What it shows | Base |
| --- | --- | --- | --- |
| 1 | `despegue` | Crouched, wings half open and low, ready to jump | `posada`, `vuelo-abajo` |
| 2 | `aterrizaje` | Wings high and open, feet forward and down, about to touch | `vuelo-arriba` |
| 3 | `mira-derecha-a` | Body as posada; pupils moved 1–2 px to her left (the viewer's right) | `posada` |
| 4 | `mira-derecha-b` | Head turned about 30°: the disc narrower on the far side, the beak off-centre | `hombro` (its half disc), `posada` |
| 5 | `mira-izquierda-a` | 3, mirrored | `np.fliplr` of 3 |
| 6 | `mira-izquierda-b` | 4, mirrored | `np.fliplr` of 4 |
| 7 | `entornados` | Eyes half closed: the upper lid down to the pupil | `posada` |
| 8 | `dormida-a` | Eyes closed (a 1 px curved line), head sunk 1 px into the shoulders, feathers a little fluffed | `ahuecada` |
| 9 | `dormida-b` | As 8, the chest 1 px higher (the breath). No `z` (section 14) | 8 |
| 10 | `pensar-a` | Eyes up and to one side, one wing tip raised to the beak, the other folded | `ala` (the raised wing), `posada` |
| 11 | `pensar-b` | As 10, eyes to the other side, or a blink | 10 |
| 12 | `escribir-a` | Head bowed 2 px, eyes down; one wing tip forward and low, as if tapping a key | `posada` |
| 13 | `escribir-b` | As 12, the wing tip 1–2 px higher | 12 |

Eleven frames to draw and two by mirroring (the posada is a mirrored half grid, so a mirrored look reads right). The
atlas grows from 13 to 26 cells (1248×64).

### 11.2 Animations

To add to `exportar.py`'s manifest (the names are those of section 5):

```json
"despegue":   {"frames": ["despegue"], "ms": [90], "loop": false},
"aterrizaje": {"frames": ["aterrizaje", "posada"], "ms": [120, 0], "loop": false},
"mira-derecha":   {"frames": ["mira-derecha-a", "mira-derecha-b"], "ms": [80, 0], "loop": false},
"mira-izquierda": {"frames": ["mira-izquierda-a", "mira-izquierda-b"], "ms": [80, 0], "loop": false},
"mira-vuelta":    {"frames": ["mira-derecha-a", "posada"], "ms": [80, 0], "loop": false},
"curiosa":    {"frames": ["posada", "ladeada", "posada"], "ms": [200, 1400, 0], "loop": false},
"dormirse":   {"frames": ["entornados", "dormida-a"], "ms": [400, 0], "loop": false},
"dormida":    {"frames": ["dormida-a", "dormida-b"], "ms": [1200, 1200], "loop": true},
"despertar":  {"frames": ["entornados", "ahuecada", "posada"], "ms": [150, 300, 0], "loop": false},
"pensar":     {"frames": ["pensar-a", "pensar-b"], "ms": [600, 600], "loop": true},
"escribir":   {"frames": ["escribir-a", "escribir-b"], "ms": [140, 140], "loop": true}
```

`mira-vuelta` uses the "a" frame of the side she looked to; the JS picks `mira-derecha-a` or `mira-izquierda-a`.
`vuelo`, `vuelo-farol`, `ciclo1`–`ciclo4` and `tu-ficha` stay. The manifest's `reduced_motion` note becomes: "no
flights or loops: only the first frame of a loop, the last of anything else".

With reduced motion, the frame each state shows: `posada`, `mira-*-b`, `ladeada`, `dormida-a`, `pensar-a`,
`escribir-a`, and no frame for a flight (she disappears and appears).

### 11.3 Order of work

16.6 can start without the new sprites: until they exist, the state machine maps each missing animation to an existing
one (`despegue`/`aterrizaje` → `vuelo`; `mira-*` → `posada`; `dormirse`/`dormida` → `ahuecada`; `pensar` →
`ladeada`; `escribir` → `ala`), and `clio-sprite.js` already falls back to `posada` for an unknown name. The real
frames replace them with a new export, without code changes.

## 12. What the chat tells the owl

Today `clio-owl.js` calls `window.clio` and listens to `clio:leaving`. The states need more; `clio.js` dispatches
these on `document` (16.5 and 16.6):

| Event | When | The owl |
| --- | --- | --- |
| `clio:open` | The panel opens (any way) | Hops onto the panel; hides the `> ask` label for the session |
| `clio:close` | The panel closes | Flies back to her perch |
| `clio:request` | A question or a trigger turn is sent | Thinks |
| `clio:answer` (`detail.words`) | The answer is in the log | Writes, for `clamp(80 × words, 1200, 4000)` ms |
| `clio:error` | The request failed | Tilts (`curiosa`), then posada |
| `clio:leaving` (exists) | Clio takes the visitor to another page | Flies off with the lantern, as today |

And `window.clio` gains `panelRect()` (the panel's rectangle, for the collision rule and the hops) and `sayInLog(id)`
(a catalog line into the log, for the cycles).

## 13. How 16.5, 16.6 and 16.8 check it

In the browser, at the widths of section 3 (1905, 1425, 1351, 1265, 1009, 375) and on home, a case, the blog, a post,
the CV and the 404:

- One Clio element per page: no launcher; the 404 keeps its button and has no owl.
- At 1425 and wider, scrolling the home page from top to bottom: at least one flight per section, she ends each
  flight beside the section's heading or at the top of the rail, and never over a clickable element (a script samples
  her box after each landing with the section 6 test and fails on a hit).
- At 1351: the same at scale 1. At 1265 and below: no flights while scrolling; on the phone and the fixed perch, she
  ducks when a link or button passes under her.
- The panel never covers the `data-main-cta` element at any desktop width, on any of the pages, scrolled to where the
  CTA is in view.
- Hover a case card: she looks toward it, and is back in `posada` within 3.3 s.
- 10 s on a case block: she tilts once; not again within 60 s.
- 60 s idle: asleep; a mouse move wakes her.
- Send a question: `pensar` until the answer, `escribir` while it lands, never `posada` in between.
- With reduced motion (DevTools rendering emulation): no movement across the screen, no looping frame.
- Keyboard only: Tab to the owl, Enter opens the panel, `Esc` closes and returns the focus to her, `/` opens and
  focuses the input.
- A returning visit with memory on shows the welcome once and then nothing else unasked; reading a case to the end on
  that visit shows no whisper. On a visit without the welcome, the whisper shows once, and never on a phone.

## 14. Decisions (Nestor, 11 Dec 2026)

Nestor answered the questions this section asked; his answers are decisions, and story 16.5 builds them.

1. **No right gutter.** The owl keeps one side on every page, the left; between 1024 and 1295 px she takes the fixed
   perch on posts and the CV too, and the panel's far-side candidates stay on the right.
2. **Scale 2 only on the wide rail** (`content_left ≥ 128`, W ≥ 1392 today). Everywhere else, the narrow rail, the
   fixed perch and the phone, she is at scale 1.
3. **The thresholds come from the container.** 1392 and 1296 count the container's empty 32 px padding as margin; the
   code measures `content_left` from the first `.container` at load and on resize, with a 16 px gap to the content
   (`CONTENT_GAP` in `static/js/clio-owl.js`), so a change to the container moves them.
4. **She perches on the panel.** While the chat is open she sits on its top edge and hops between its corners in the
   cycles (section 8); cycle 5 flies her off it for the rest of the page view.
5. **Timings as written:** 60 s to sleep, 10 s to tilt, 3 s of looking, 6 s for the whisper, 8 s for the welcome. They
   are the `TIMINGS` block of `static/js/clio-owl.js` (the welcome's 8 s is also `BALLOON_MS` in `clio.js`, every
   balloon's).
6. **`> pregunta`** on Spanish pages.
7. **No `z`** in `dormida-b`: the breath alone.
8. **"Send Clio to sleep" lasts until the tab closes** (11 Dec 2026, for story 16.6): nothing wakes her in that tab,
   no key and no element, and it is the switch that turns the `/` and `?` shortcuts off (WCAG 2.1.4, section 7.2).

As built in 16.5, where this document left a choice:

- The rail position is the page's existing perch (`high` under the header on cases, a case, a service and the CV;
  `low` elsewhere), at `left: 16px`; she does not follow sections until 16.6. Fixed and phone perches are bottom left
  on every page.
- `data-main-cta`: the home's hero "Let's work together"; elsewhere the contact section's "Write to me" (a case, the
  cases, a service, how I work); the CV's "Download PDF"; the contact form's "Send Now"; the blog list's newsletter
  "Join Now"; the error pages' "Back to homepage". Posts and about have none. "Join Now" only exists with the
  newsletter on, and "Download PDF" only with a PDF for that language: without them, those pages have none.
- On a phone or a page without the owl, a pending welcome is not a balloon: on the next opening of the chat the
  returning-visitor turn carries it, or, after an expired record, `memory-expired` is a line of Clio's in the log.

As built in 16.6:

- The rail replaces the page's perch: `data-perch="rail"` at the height `--owl-y`. The stops are marked with
  `data-clio-stop` on the home, a case, the blog list, a post and the CV; with a value, the element's descendants that
  match it are stops too (`data-clio-stop=".case-card"` on the home's cases, `".post-card"` on the blog's list, `"h2"`
  on a post's body and the CV). Other pages use the generic rule. Stops less than 24 px apart are one.
- The reading line is 35 % down the view, but over the page's last screen of scrolling it slides down to the view's
  bottom: the last sections, which can never reach 35 %, still become current, so every section has its turn.
- A flight's time is `--owl-flight`, set before each flight; she plays `despegue` for 90 ms, `vuelo`, and
  `aterrizaje` for the last 120 ms. A flight that cannot leave the rail's bounds or find a free place within one owl
  height does not start, and the next scroll stop tries again. Where she sits stops being free (a scroll within a
  section, the main column resizing): the nearest free place, else off the left edge (`data-ducked`).
- Ducking (`data-ducked`) is a 150 ms `transform`, down by her height plus her gap on the fixed and phone perches, and
  never while she has the keyboard's focus (the focus is never out of view). On a fixed or phone perch, text is not an
  obstacle, only clickable elements are. On a phone at the top of the home she starts ducked: the hero's links are
  under her corner.
- Priorities are those of section 5.2; thinking and writing are states the chat sets, which every reaction ends in
  (`pensar`, `escribir`), and a flight lands in them. A click during a cycle's animation while Clio thinks plays
  nothing (the cycle's line and hop still happen). An error tilts her (`curiosa`) where she is not flying.
- A tilt the minute does not allow is not kept for later: the block is not marked, and 10 s more on it (after a
  scroll) tilts her once the minute is over.
- The fallbacks of section 11.3 are `FALLBACKS` in `static/js/clio-owl.js`; with reduced motion `curiosa` shows the
  `ladeada` frame. `clio-sprite.js` exposes the sheet's `animations` and `frames` and announces `clio-sprite:ready`.

As built in 16.8:

- The whisper's lines are the catalog's `case-read-whisper-1`, `-2` and `-3` (catalog v8), and a click on its words
  sends the trigger turn `case-read-whisper`. Each whisper picks one at random among those the catalog has in the
  page's language. Without the lines, or without the trigger (Clio refuses a trigger it does not know), there is no
  whisper.
- The end of a case: on a case page, the bottom of the last `.case-block` above the reading line (the sliding line of
  16.6), at a scroll stop; on a page of case cards (the home, and the cases list), a card's bottom inside the view and
  above the reading line. A card passed while scrolling, then left above the view, does not count.
- "Before the visitor has scrolled" (a first visit): a scroll counts once the visitor's own wheel, touch, key or
  pointer came first on that page, so the browser restoring the scroll or a link to a fragment does not. On a visit
  "Remember me" counts again, any scroll stop counts.
- The 1.2 s run from the scroll stop. The stop that reaches the case's end may also start her flight to the section
  beside it: she lands within the 1.2 s, and the whisper needs her landed then. Any scroll before it cancels it; the
  next stop decides again. With no room, nothing shows and nothing counts, and the next stop at the end of a case tries
  again.
- It is a balloon of `clio.js` with a 6 s life (`TIMINGS.whisperMs`) and a line look (`.clio-balloon--line`): the
  balloon's border and accent bar, Roboto Mono 13 px, the `> ` prompt in CSS (silent for screen readers), a 160 ms
  fade that reduced motion removes. Its words are a button (so the keyboard can open the chat too), described "Opens
  the chat with Clio" / "Abre el chat con Clio"; the × is the balloons' "Close". It wraps when the line is longer than
  its width, and where the margin is narrow it reaches over the page as the welcome does, where section 6 allows (in
  the view's bottom quarter that can be over a heading).
- While it shows she is in `mira-derecha` (above looking and tilting, below thinking, like the welcome), and back to
  `posada` when it goes; a flight or a duck closes it, as it does the welcome. Shown, it marks `clio-spoke`, and its id
  travels with the next request like any phrase she said.

Follow-ups after review (the reviews of 16.6 and 16.8):

- **The whisper is the visit's message, all of it.** Shown, it settles the return welcome and drops the
  returning-visitor turn (`visit.welcome = null`, `visit.hint = false`): a welcome waiting for room never follows it,
  and opening the chat afterwards sends no returning-visitor turn. The welcome balloon still leaves that turn in place:
  the turn continues the welcome in the conversation, as §9.1 says, so opening the chat checks only whether *another
  tab* of the visit spoke.
- **Per visit, not per tab (FR90).** With "Remember me", the record in local storage gains one key, `spoke`: the number
  of the visit whose message was said (`{conversationId, visits, last, spoke}`). A tab reads its own `clio-spoke` and
  the record (`spoke === visits`); a new visit drops the key, so a stale mark never silences the next visit. Without
  memory a tab is the visit, as before, and nothing is written to local storage: only a record that already exists
  (made by a click, story 15.7) gets the mark. Checking the box after the visit spoke carries the mark into the new
  record. The privacy policy says so.
- **Not while a question could not be sent.** The whisper is not offered while the send button is disabled: a 429's
  wait (which survives page changes), Clio off, a turn on its way. Its click would open the chat without the trigger
  turn and spend the visit's message.
- **Never over another balloon.** With a balloon up (one the visitor caused, as the theme protest) the whisper is not
  shown and does not count; the next scroll stop at the end of a case tries again.
- **Never over her label.** Below her, the whisper (and the welcome) goes under the `> ask` label, which is also
  avoided as a rectangle; the label stays where it is.
- **Accessibility and old Safari.** The whisper's words are described by a visually hidden span (`aria-describedby`)
  instead of `aria-description` (ARIA 1.3, unevenly announced). The `> ` prompt has a plain `content` before the one
  with alternative text, which Safari before 17.4 drops whole.
- **She sleeps again.** Every input after she woke arms the next minute, so she falls asleep each time the visitor
  leaves her alone, not once per page view.
- **The rail after a flight.** A scroll stop during a flight was dropped; she now looks at the rail again when she
  lands (and falls back to keeping her place free), and the label is checked there too.
- **The collision rule, in two more places (NFR27).** Losing the focus on the rail checks her place, as it already did
  on the fixed perches; a resize that changes only the height checks the fixed and phone perches.
- **"Send Clio to sleep" from the panel's edge** hides her at once: playing `dormirse` there would leave her over the
  page for 600 ms after the panel closed. Elsewhere she still plays it where she is.
- **A turn already on its way when she starts** (a restored panel's returning-visitor turn): `clio.busy()` tells the owl,
  and she starts in `pensar`.
- **The rail's search** measures each text block's line boxes once for the whole search, not once per place tried.

## 15. Contextual entries: asking about what is read (16.7)

As built in story 16.7 (FR88, FR89): three ways into the chat that bring the reading with them. They are not a new
launcher and say nothing unasked (FR90): each opens the chat as the panel always opens (`clio:open`, the owl hops on
it), puts a suggested question in the field, selected, and sends nothing. They never fire the returning-visitor turn.

| Entry | Where | What it carries | Suggested question |
| --- | --- | --- | --- |
| `> ask clio` (`> pregúntale a clio`) | Each case card (home, cases, a service), after its links | `section`: the case's title | "What was this case about, and how did he solve it?" |
| `ask Clio` (`pregúntale a Clio`) | Under text selected inside one `[data-clio-reading]` region: each `.case-block` of a case, a post's summary and body | `fragment`: the selection; `section`: the nearest heading before it in the region (none before a post body's first heading) | "Can you explain this part?" |
| `ask clio` (`pregúntale a clio`) | The bottom right of each code block of a post's body, in a strip kept under the code | `fragment`: the code; `section`: the nearest heading | "What does this code do?" |

- **Pending context.** Shown above the field as one quiet line, `about: <title>` or `about: “<the quote's start>…”`
  (`sobre:`), with a × ("Don't send this with the question"); the field is described by it. The next question, and
  only a question, carries it; then it goes, unless the question got no answer (an error, a 429), when it waits again
  for the next try. The suggested question never replaces what the visitor typed in the field. A trigger turn (the owl's first click, the whisper's) never carries it
  and leaves it pending. The ×, "New conversation" and leaving the page drop it. Only the label stays, on the
  visitor's own line in the log (with the chat in session storage; nothing in local storage).
- **Caps** (clio.js, as Clio checks them): `section` one line, at most 120 characters, cut with `…` like `page_title`;
  `fragment` at most 500 and, with the message, `page_title` and `section`, at most 1500 (`VISITOR_TEXT_MAX_CHARS`);
  control and invisible characters dropped, U+2028, U+2029 and `\r\n` as `\n`, tabs as spaces. A 400 to a turn that carried them is
  sent once more without them (what Clio said on the page rides with the retry); a second failure is the usual error.
- **The selection button** shows only for a selection with words in it, wholly inside one region, touching no `nav`,
  `footer`, form, field, Clio's chat or owl (her own buttons in the text do not count), 150 ms after the selection
  settles; a selection ending at the next block's start (a triple-click) counts as ending after the words before it.
  It goes in the DOM right after the selected block, and out of it when hidden, so Tab reaches it next; since a pointer's selection focuses the page's `main` (`tabindex -1`),
  Tab from there goes to it too. It goes when the selection does (unless it has the focus), on `Escape` (its focus
  going to `main`), and never
  shows while Clio sleeps. The card and code buttons still open the chat while she sleeps, as the error pages' "Ask
  Clio" does.
- **Accessibility.** All three are `<button>`s with `aria-haspopup="dialog"` and `aria-controls="clio-panel"`, a
  visible focus ring and terminal style (Roboto Mono, square corners, the accent). The card's is rendered hidden and
  translated by its template, named "ask clio: <the case's title>"; the selection and code buttons are made by
  `static/js/clio-ask.js` with the chat's translated words (`data-text-ask-*`). Without JavaScript or without
  `CLIO_URL`, none shows.
- **The owl.** The entries are clickable, so the collision rule keeps her off them; she looks toward the card's like
  any button. Nothing else of 16.5, 16.6 and 16.8 changes.
