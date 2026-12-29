# promptwrought-site

The site behind [promptwrought.com](https://promptwrought.com). One static page,
`index.html`, plus the brand `design-system/` and `assets/`.

## Adding an issue

A word appears in two places: the "lexicon so far" on the front page, and the Type
Case at `/calendar`. Both are generated from the same source — one JSON file per
issue — so that file is the only thing written by hand.

Don't edit either output. Everything between `<!-- lexicon:start -->` and
`<!-- lexicon:end -->` in `index.html` is overwritten, and so is the whole of
`calendar/words.js`.

Lost? One command tells you where everything stands — what has gone out, what is
next, whether the pages are current, and whether it is safe to push:

```bash
python3 tools/build-lexicon.py --status
```

1. Start the file with `--new <word>`, which works out the number, the week and
   the release date for you. Then fill it in from Verbarium:

   | field        | notes                                                        |
   | ------------ | ------------------------------------------------------------ |
   | `no`         | issue number; drives the `Nº` counter, the ordering, and the calendar week |
   | `word`       | the headword                                                  |
   | `pos`        | part of speech, e.g. `n.` or `n. & v.`; written out in full on the calendar |
   | `pron`       | pronunciation, backslash-delimited — escape as `\\` in JSON   |
   | `tag`        | the one-word category pill, e.g. `Asking`, `Keeping`          |
   | `definition` | the sense line under the headword                             |
   | `etymology`, `in_use`, `the_case` | the three fields below it                |
   | `issueUrl`   | the Substack link; the calendar's "Read issue" link stays hidden while empty |
   | `note`       | optional; an aside shown under the definition on the calendar |
   | `next_word`  | the word the closing line promises next; must match the next issue's `word`, and may be blank only on the newest issue |

   Values are HTML fragments, so `<em>` works. A bare `&` is escaped for you.
   `in_use` is wrapped in `<cite>` and curly quotes — write it bare.

2. Regenerate and read the diff:

   ```bash
   python3 tools/build-lexicon.py && git diff
   ```

   Entries render newest first. `--check` exits non-zero if either output is stale,
   and writes nothing.

3. Commit. **Push after the Substack issue has actually gone out** — pushing early
   puts the word on the site before subscribers get the email.

   You don't have to hold that in your head. Install the hook once per clone and
   `git push` refuses until the send has happened:

   ```bash
   ln -sf ../../tools/pre-push .git/hooks/pre-push
   ```

   It compares against 13:31 on the Tuesday, not just the date — on publication
   morning the date has arrived hours before the email does. `git push --no-verify`
   overrides it if you ever need to.

   Only pushes that update `main` are gated, because only `main` deploys. Parking
   work on a feature branch and opening a pull request are never blocked.

   **The hook cannot see a merge.** It is a git hook: it runs on `git push` from a
   clone, reads the refs git is about to send, and stops the ones bound for `main`.
   Merging a pull request on GitHub happens on their servers — no clone, no push,
   no hook — and Netlify builds the result within a minute or two.

   So a second guard covers that path: `.github/workflows/publish-guard.yml` runs
   `--check` and `--ready` on every pull request, against what `main` *would* be if
   you merged. The **word has gone out** check stays red until the release moment,
   which is what turns the merge button red with it. You can still prepare a branch
   the night before and merge it from a phone once the email has landed — now the
   *once* is enforced rather than remembered.

   One catch worth knowing: a red check only *blocks* a merge if it is marked
   required under Settings → Branches. Otherwise GitHub shows it and lets you merge
   anyway.

   One more thing a feature branch does not hide: Netlify builds a **deploy preview**
   for every pull request, at a public (if unlisted) URL. The word is not on
   promptwrought.com, but it is on the web. Nobody finds those URLs without the pull
   request, so this is a small exposure rather than a leak — worth knowing rather
   than worrying about.

### How an issue becomes a calendar week

Issue 001 went out on Tuesday 28 July 2026 (week 031) and one follows every week, so
the number alone gives the date, the year and the week: issue 023 is 2026 week 053,
issue 024 is 2027 week 001. It is worked out for you, across the end of any year.
Weeks with no issue render sealed if they are still to come, blank if their date has
passed.

The Type Case has a tray for each year and a switch between them. It opens on the
year of the newest word. Each new year needs one line by hand: its volume number, in
`VOLUMES` at the top of `calendar/app.js`.

## Design system

`design-system/` mirrors the Promptwrought Claude Design project. `_ds_manifest.json`
is generated remotely and gitignored. Fonts are vendored — see `design-system/FONTS.md`.
