# CLAUDE.md

Guidance for Claude Code and other AI assistants working in this repository.

`README.md` is the human-facing guide to adding an issue and stays the source of
truth for that workflow. This file covers what an assistant needs on top of it:
the shape of the repo, the two generated files, and the conventions that are easy
to break without noticing.

## What this is

The site behind [promptwrought.com](https://promptwrought.com) — a newsletter
that coins one word at a time for the craft of talking to machines. There is
**no framework, no bundler and no dependency manifest**. The only tooling is one
Python script, standard library only — and one GitHub Actions workflow that runs
that same script on pull requests, which is the whole of the CI. A second
workflow runs none of this repo's code: after an issue lands on main it tells
another repository so (see *After the merge* below).

It has two surfaces:

- **The front page**, `index.html` — the current word and the lexicon so far.
- **The Type Case**, `calendar/` — a tray of compartments, one per ISO week, for
  each year of the run, served at `/calendar`. A switch chooses the year.

The newsletter itself lives on Substack; the site links out to it and does not
host the archive.

## Layout

```
index.html              the front page — markup + inline <style>, self-contained
calendar/
  index.html            the Type Case page
  words.js              GENERATED — every week of every year; do not hand-edit
  app.js                the tray, plain browser JS, no build step
  style.css             maps --pw-* tokens onto local names; light + dark
issues/00N-<word>.json  one issue; the only file written by hand
tools/build-lexicon.py  generates both outputs from issues/*.json (stdlib only)
design-system/          brand reference sheets + tokens.css
assets/                 logos, wordmarks, mastheads (PNG) + lockup HTML
.github/workflows/
  publish-guard.yml     runs --check and --ready on every pull request
  latest-issue-trigger.yml  after an issue file lands on main, starts
                        profile-page's card workflow
```

Those two workflows are the only files under `.github/`. There is no test suite
and no package manifest.

## Deployment

**Netlify builds from the repo on push.** There is no build command to run and
no artifact to produce — the pushed files *are* the site.

Nothing about the deploy lives in this repo: there is no `netlify.toml`, no
`_redirects`, no `_headers`. Site settings, the publish directory, and the domain
are configured in the Netlify dashboard. So you cannot change deploy behaviour
from here, and adding one of those files would silently start overriding the
dashboard — don't, without asking.

The practical consequence is the next section: **a push to the deploy branch is a
publication**, live in a minute or two, with no gate in between.

## Commands

Python 3 standard library only; no install step, no virtualenv.

| Task | Command |
|---|---|
| Where things stand | `python3 tools/build-lexicon.py --status` |
| Start the next issue file | `python3 tools/build-lexicon.py --new <word>` |
| Regenerate both outputs | `python3 tools/build-lexicon.py` |
| Verify both are current | `python3 tools/build-lexicon.py --check` |
| Is it safe to push? | `python3 tools/build-lexicon.py --ready` |
| Substack SEO copy to paste | `python3 tools/build-lexicon.py --seo [word]` |
| Preview locally | `python3 -m http.server` then open `/` or `/calendar/` |

`--status` is the orientation command: what has gone out, what is next, whether
the outputs are current, whether pushing is safe. Start there.

`--check` writes nothing and exits non-zero if **either** output is stale, or if
generating would refuse (an unfinished issue, or a broken chain of teases). Run
it before you commit; it is the closest thing this repo has to a test.

`--new` scaffolds `issues/00N-<word>.json` with the number and week worked out
and `issueUrl` guessed from the usual `/p/<word>` pattern — verify that against
Substack. A scaffold is deliberately unusable: generating refuses while any issue
is missing a field in `REQUIRED`, so a half-written entry cannot reach either
page with an empty definition.

## One source, two generated files

`issues/00N-<word>.json` is the only file you write by hand. `build-lexicon.py`
generates everything else a word appears in:

**1. The lexicon region of `index.html`** — everything between these markers, and
nothing else:

```html
    <!-- lexicon:start -->
    <!-- lexicon:end -->
```

The marker indentation (four spaces) is part of the contract; the script matches
the exact string. Everything outside the markers is hand-written and untouched.

**2. The whole of `calendar/words.js`** — every week of every year
the run has reached, regenerated from scratch
every run. The file has a "GENERATED FILE — do not edit by hand" banner. Anything
typed into it is overwritten without warning.

**Never hand-edit either.** Edit the issue JSON and re-run the script.

Two fields reach *neither* output. `seo_title` and `seo_description` are copy
for Substack's own SEO fields, which live in Substack's editor, where nothing
is versioned and nothing counts the characters. They are kept beside the word
so they can be reviewed with the rest of the entry, and `--seo` prints them
unwrapped, with lengths, to be pasted in one go. They are deliberately absent
from `REQUIRED`: a missing one is a chore outstanding, never a reason to
refuse to build. `SEO_TITLE_MAX` and `SEO_DESC_MAX` are where Google
truncates, not where it penalises — over-length is a warning, not an error.

How they render:

- Lexicon entries are sorted by `no`, shown **newest first**; the `Nº` counter
  takes the highest `no`; the closing line names the newest issue's `next_word`.
- Field values are **HTML fragments** — `<em>` survives as written. A bare `&` is
  escaped for you; an existing entity like `&amp;` is left alone.
- `in_use` is wrapped in `<cite>` and curly quotes by the script — write it bare.
- Each entry gets `id="<word>"`, so every word is deep-linkable as
  `promptwrought.com/#misask`. Link the Substack issue at that anchor, not at
  the bare front page.
- The region ends with a `schema.org` **`DefinedTermSet`** in a
  `<script type="application/ld+json">` block — one `DefinedTerm` per word, its
  `description` the definition as plain prose and its `sameAs` the `issueUrl`.
  `plain()` strips the tags and entities that the markup wants and structured
  data does not. It is generated with the markup, so it cannot drift; there is
  nothing to hand-maintain, but a malformed field will now show up in Google's
  Rich Results Test as well as on the page.
- On the calendar, `pos` is expanded to long form (`n. & v.` → `noun & verb`).
  An abbreviation not in `POS_WORDS` passes through **with a warning** rather
  than failing — check stderr after adding an unusual part of speech.

## The week arithmetic

Issue 001 went out on Tuesday 28 July 2026 and one follows every week, so **an
issue's number gives its date by counting weeks** (`release_date()`), and the date
gives its ISO year and week (`slot_for()`). Issue 001 is 2026 week 031, issue 023
is 2026 week 053, issue 024 is 2027 week 001. Weeks with no issue render sealed if
still to come, blank if their date has passed.

Worth knowing before you touch this:

- **There is no end of year to handle.** 2026 has 53 ISO weeks and most years have
  52; `weeks_in()` works it out. The script used to stop at the end of 2026 with
  `VOLUME_YEAR` and `TOTAL_WEEKS`; neither exists now, here or in `app.js`.
- **`words.js` is one file for every year.** Each slot carries `year`, `week` and
  the `issue` number it holds. `app.js` reads all three from there and repeats no
  arithmetic of its own.
- **A new year's tray appears one issue early.** `years_reached()` runs to the year
  of the *next* issue, so the tray is there, sealed, before its first word. It
  depends on the issue files and never on today's date; otherwise `--check` would
  start failing at new year by itself.
- **The page opens on the newest word's year**, so it moves to a new year when that
  year's first issue lands, not on 1 January.
- **`#week-31` means 2026, for good.** Those links were shared when there was one
  tray. Every later year writes its own, as `#2027-week-1`.
- **Each new year needs one line by hand:** its Verbarium volume in `VOLUMES` in
  `calendar/app.js`. Without it the masthead shows the numerals alone.
- **Week 53 is drawn as a full-width bar** across the bottom of the thirteen-column
  tray, where it would otherwise sit alone on a fifth row. Below 60rem it is an
  ordinary compartment. The rule in `calendar/style.css` repeats the first `--cols`
  breakpoint, so change the two together. A 52-week year never triggers it.

`calendar/app.js` parses dates with `Date.UTC` by hand rather than
`new Date(string)`, because a bare date string is read as midnight UTC and lands
on the previous day for anyone west of Greenwich. This is commented in the file.
Leave it alone — `new Date(iso)` looks tidier and is wrong.

## How `design-system/` reaches each surface — they differ

This is the thing most likely to waste your time, and the two pages do **not**
behave the same way.

| Surface | Links `tokens.css`? | Names it uses |
|---|---|---|
| `index.html` (front page) | **No** — self-contained inline `<style>` | `--ink`, `--parchment`, `--hot-metal` |
| `calendar/` | **Yes** — `../design-system/tokens.css` | `--pw-*`, remapped to `--surface`, `--text`, `--accent` |

So editing `design-system/tokens.css`:

- **changes the calendar**, which consumes those tokens through `style.css`;
- **changes nothing on the front page**, which holds its own copy of the values.

A brand change intended to reach both must be made in `tokens.css` *and* in the
inline `<style>` of `index.html`. Say so in the commit — they drift apart
otherwise, and nothing catches it.

`calendar/style.css` defines a semantic layer (`--surface`, `--text`, `--accent`,
`--rule`, `--edge`) on top of the brand tokens, so **dark mode is a reassignment
of that layer** under `:root[data-theme="dark"]`, not a second set of rules. Add
a colour by adding it to the semantic layer in both blocks — never by hardcoding
a hex in a component rule. The front page has no dark theme.

`design-system/` otherwise mirrors the Promptwrought Claude Design project. Each
sheet is standalone HTML with tokens inlined so it renders with no build step.
`design-system/_ds_manifest.json` is generated remotely and gitignored — do not
create it by hand.

## House rules for anything visual

Stated in `design-system/README.md` and `FONTS.md`, and deliberate. Breaking one
is immediately visible as off-brand.

- **Nothing is bold.** Emphasis is italic throughout. The only weight change is
  between display 500 and 600. A bold run in a serif at body size reads as a
  second typeface.
- **Radius is zero, everywhere.** The system is rules and rectangles. One rounded
  corner reads as a different brand.
- **The accent has three values, not one.** `#c2451c` measures 3.9:1 on parchment
  — fine for marks and display type at 24px+, below AA at body size. Use
  `#a63914` for accent text and fills on light, `#e0703f` for accent text on ink.
  Both measure 5.1:1. `calendar/style.css` already picks the right one per theme.
- **Rules vs. control edges are different tokens.** A divider may be faint
  (`--rule`); the edge of something clickable may not (`--control-edge`, 3:1
  minimum). Never use a rule token for a control boundary.
- **Every font rule states its weight.** Cormorant Garamond's variable default
  instance is 300 (Light), so any rule omitting a weight renders noticeably
  thinner than intended.
- **Size tokens are never named after text or type.** Families are `--pw-font-*`,
  sizes are `--pw-size-*`. Design tooling classifies custom properties by name: a
  size called `--pw-text` gets mined for a font family and yields a phantom
  entry. `FONTS.md` documents the incident that set this rule.

Contrast is a standing commitment: every text node on the live site clears WCAG
AA, in both themes. If you change a pairing, measure it rather than eyeballing.

## Publishing discipline

**Commit freely; push deliberately.** From `README.md`:

> Push after the Substack issue has actually gone out — pushing early puts the
> word on the site before subscribers get the email.

Netlify makes this literal: a push to the deploy branch goes live within a minute
or two, unreviewed. There is no staging step to catch a word that has not been
emailed yet. Treat pushing to that branch as pressing publish; feature branches
are free.

This is enforced in four places, weakest to strongest. The first three are local
and none of them stops a merge on GitHub, which is the way a prepared branch
usually reaches the site; the fourth exists to cover exactly that.

The script **warns on stderr** while an issue's publication moment is still ahead.
A warning is not a failure — the build still writes, because preparing the files
early is the normal way to work. Read the output rather than trusting the exit
code.

`--ready` **exits non-zero** while any issue file describes a word that has not
gone out, and `tools/pre-push` wires that into `git push`. The hook reads the refs
git is about to send and gates **only those bound for `refs/heads/main`**, since
only main deploys — pushing a feature branch or opening a pull request is never
blocked. It has to be linked into place once per clone, because `.git/hooks/` is
not version controlled:

```bash
ln -sf ../../tools/pre-push .git/hooks/pre-push
```

`git push --no-verify` bypasses it. That is the intended escape hatch, not a
workaround — but if you reach for it, know what you are publishing.

**And a merge is not a push.** This is the gap in the guard, and it is structural
rather than a bug. `tools/pre-push` is a git hook: it runs in a clone, on `git
push`, against the refs git is about to send. Merging a pull request on GitHub
runs on their servers — no clone, no push, no hook — and Netlify builds `main`
straight afterwards. So the merge button publishes without consulting `--ready`
at all, and it is how issues actually reach the site when the work was prepared
on a branch. Nº 006 went live five days early exactly this way — which is why the
fourth enforcement point below exists.

**`.github/workflows/publish-guard.yml` runs the same checks where the merge
happens.** Two jobs on every pull request against main: *outputs current* runs
`--check`, *word has gone out* runs `--ready`. Both check out the pull request's
**merge result** rather than its head, so each answers the question that actually
matters — what would be true of main if this were merged now.

Two things about it are easy to get wrong:

- **A red job does not block a merge on its own.** Both have to be marked required
  under Settings → Branches → branch protection for `main`. Untick that and they
  are advice, not a gate. Nothing in this repo can tell you which they are; check
  the setting rather than assuming.
- **It only works because `PUBLISH_ZONE` is named.** Runners are UTC, so a naive
  13:31 would read as 13:31Z and hold the guard shut for an hour after the email.
  That is the same bug the local script had; don't reintroduce it here.

While an issue is prepared and waiting, *word has gone out* is red only on a pull
request whose merge result contains the unsent issue file — the one carrying the
word, or a branch cut from it. Unrelated pull requests stay green: the word lives on
its own branch, not on main, so merging them into main leaves main without it. Only
if an unsent word were already on main would every pull request go red, and by then
it would already be live. Unrelated work does not wait on a prep week.

**A feature branch is free of the deploy, not of the web.** Netlify builds a deploy
preview for every pull request, at a public though unlisted URL. Preparing an issue
early therefore puts the unsent word online, off promptwrought.com but reachable by
anyone holding the link. The exposure is small — nobody finds a preview URL without
the pull request — but "feature branches are free" is a statement about the live
site, not about secrecy.

**The comparison is a moment, not a date.** `PUBLISH_TIME` is 13:31, matching the
Substack slot, and `release_moment()` combines it with the Tuesday. This is the
whole point of the guard: on publication morning the date has already arrived and
the email has not, so a date-only check waves the entire morning through.

**And the moment carries a zone.** `PUBLISH_ZONE` is `Europe/London`, so 13:31
means 13:31 in London wherever the script runs; `current_moment()` is the other
half of every comparison and returns an aware `now` in the same zone. Both sides
have to stay aware — a naive `datetime.now()` anywhere in this file raises a
`TypeError` on comparison rather than failing quietly, which is the intended
behaviour. Don't "fix" it by dropping the zone: on a UTC machine — a CI runner,
a cloud dev container — a naive 13:31 reads as 13:31Z and holds the guard shut
for an hour *after* the email has gone. `ZoneInfo` also tracks the clock change,
which the run crosses twice a year, so a fixed offset would be wrong for half of
it.

The structural guard, still the strongest, is that a word only reaches either
output once its issue JSON exists and is complete.

**And only in the slot the issue before it promised.** Every issue's closing
line names the next word, and once that email has gone the promise is public.
`broken_chain()` holds each issue's `next_word` against the `word` of the issue
numbered one higher, and generating refuses on a mismatch, naming both issues. A
blank counts as a mismatch wherever a next issue exists. The newest issue alone
may leave `next_word` empty. The comparison ignores case and surrounding spaces.
It runs inside `--check`, so a broken chain also turns *outputs current* red on
a pull request.

Unlike *word has gone out*, this guard ignores the clock, so it holds at any
hour. The publish-time guard asks whether it is late enough. This one asks
whether it is the right word. On 26 Sep a drafting run working from a superseded
order produced handfinish as Nº 010, after verifidget had already promised
ghostwrought, and the time check alone would have let it through at 13:31. The
sent email is the record: if an issue file and its live post disagree, fix the
file.

## After the merge: telling profile-page

Another repository reads this one. `emmadarlingt-hue/profile-page` (the site at
emmadarling.dev) shows a "Latest issue" card, and its workflow `latest-issue.yml`
rebuilds the card from `issues/*.json` here, then opens a pull request there.

`.github/workflows/latest-issue-trigger.yml` starts that workflow whenever a push
to main changes an issue file. It exists because the timer profile-page relied on
was not kept: GitHub started its scheduled runs 5 to 10 hours late through
October and November 2026, and 22.6 hours late on 1 Dec. A run started by a push
begins within seconds. profile-page keeps its timer as the fallback.

What that means when working here:

- **The file names in `issues/` are a contract with another repo.** profile-page
  matches `NNN-word.json` and reads fields such as `no`, `word` and `definition`.
  Renaming the folder or the pattern breaks the card, and nothing in this repo
  will say so.
- **The release arithmetic is copied there, not read from here.** profile-page's
  `tools/update-latest-issue.py` counts weeks from its own copy of the first
  release date and the 13:31 send. Change either here and change it there too.
- **It needs the secret `PROFILE_PAGE_DISPATCH_TOKEN`**: a fine-grained token
  limited to profile-page, permission Actions read and write. It expires. When
  it does, the trigger's run goes red and GitHub emails; the card then waits for
  the timer. Replace the secret; nothing in the files changes.
- **It is named, not discovered.** The trigger asks for `latest-issue.yml` on
  profile-page's `main` by name. Rename either and the request returns 404.
- It publishes nothing. The pull request in profile-page still waits for a merge.

## Git

- Work on a feature branch; open pull requests as drafts.
- Imperative-mood commit subjects, with a body explaining *why* when the change
  is not self-evident.
- Push with `git push -u origin <branch-name>`.
- When you add an issue, commit the JSON **and both regenerated outputs**
  (`index.html`, `calendar/words.js`) together — a commit missing one leaves
  `--check` failing for whoever pulls next.

## Known wrinkles

- `assets/.DS_Store` is still tracked, though the root one has been removed and
  `.DS_Store` is in `.gitignore` — the ignore rule does not untrack files already
  committed. `git rm --cached assets/.DS_Store` finishes the job.
- `athenadarling/` is gitignored: it is a separate project with its own git repo
  that happens to sit inside this folder, and without the ignore git offers to
  swallow it as a submodule. It is not part of this site.
- The design system depends on Google Fonts at render time. The five font files
  *are* vendored under `design-system/fonts/` with their OFL licences, but nothing
  currently loads them locally — self-hosting means swapping the `@import` in
  `tokens.css` for `@font-face` rules.
- The subscribe control is a plain link to Substack, not a form. Intentional:
  Substack's API sends no `Access-Control-Allow-Origin`, so an in-page form
  cannot submit to it. There is a comment in `index.html` saying so.
- `calendar/words.js` is loaded as a plain `<script>` defining a global `WORDS`,
  read by `app.js`. No modules, no imports, load order matters.

## Maintaining this file

Keep it true. If you change a command, a marker, a directory, a constant, or one
of the house rules, update this file in the same commit. Base additions on files
you have read and commands you have run — not on what a project of this kind
usually looks like.
