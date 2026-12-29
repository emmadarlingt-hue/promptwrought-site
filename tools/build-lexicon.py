#!/usr/bin/env python3
"""Render issues/*.json into the two places a published word appears.

One issue is one JSON file, and it is the only file you write by hand.
From it this script generates:

  index.html        everything between the <!-- lexicon:start --> and
                    <!-- lexicon:end --> markers, and nothing else: the
                    Nº counter, the word entries (newest first), and the
                    closing "forthcoming" line.

  calendar/words.js the whole file — a slot for every week of every year
                    the run has reached, filled in where an issue exists
                    and left empty where it does not. Don't hand-edit it; your edit will be lost.

    python3 tools/build-lexicon.py                 rewrite both
    python3 tools/build-lexicon.py --status        where things stand
    python3 tools/build-lexicon.py --new <word>    start the next issue file
    python3 tools/build-lexicon.py --check         exit 1 if either is stale
    python3 tools/build-lexicon.py --ready         exit 1 if a word is unpublished

If you only remember one, remember --status. It says what has gone out,
what is next, whether the generated files are current, and whether it is
safe to push yet.

Field values are HTML fragments — <em>, <cite> and the like are kept as
written. A bare & is escaped for you; a real entity such as &amp; is left
alone.

Nothing here talks to Substack. Sending the issue and pushing the site are
two separate acts, and the site changes only when you push. --ready is the
backstop: it fails while any issue file describes a word whose publication
moment has not arrived, and tools/pre-push wires it into `git push`.
"""

import html
import json
import re
import sys
import textwrap
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
ISSUES = ROOT / "issues"
INDEX = ROOT / "index.html"
WORDS_JS = ROOT / "calendar" / "words.js"

SITE = "https://promptwrought.com"

START = "    <!-- lexicon:start -->"
END = "    <!-- lexicon:end -->"

WIDTH = 112

# ── the calendar ──────────────────────────────────────────────────────────
# Issue 001 went out on Tuesday 28 July 2026 and one follows every week, so
# an issue's number gives its date by counting weeks, and the date gives the
# ISO year and week — which compartment of which tray. Nothing here has to
# know how long a year is: 2026 has 53 ISO weeks and 2027 has 52, and the
# run crosses from one to the other without a special case.
#
# profile-page keeps its own copy of these two facts. Change both together.
FIRST_RELEASE = date(2026, 7, 28)
TUESDAY = 2  # in ISO numbering Monday is 1

# The Substack slot. This is the whole reason the guard is worth having:
# on publication day the date has already arrived hours before the email
# does, so anything comparing dates alone reads as safe all morning.
#
# The zone is named rather than assumed. 13:31 means 13:31 in London, and
# a naive datetime would instead mean 13:31 wherever the script happens to
# run — an hour out on a UTC machine such as a CI runner or a cloud dev
# container, which holds the guard shut for an hour after the email has
# gone. ZoneInfo also handles the clock change: the run crosses it twice
# a year, so a fixed offset would be wrong for half of every year.
#
# The minute matters. The send is 13:31, and a guard set to 13:30 opens a
# minute before the email — small, but a guard that is approximately right
# is one you stop trusting. Keep this equal to the Substack slot; the
# scheduled time in pipeline.private.js is the other half of the pair.
PUBLISH_ZONE = ZoneInfo("Europe/London")
PUBLISH_TIME = time(13, 31)

# The homepage sets part of speech in dictionary abbreviations; the
# calendar writes them out. Anything not listed here is passed through
# untouched, with a warning, so a new abbreviation fails loudly.
POS_WORDS = {
    "n.": "noun",
    "v.": "verb",
    "adj.": "adjective",
    "adv.": "adverb",
    "prep.": "preposition",
    "int.": "interjection",
}

ORDINALS = [
    "first", "second", "third", "fourth", "fifth", "sixth", "seventh",
    "eighth", "ninth", "tenth", "eleventh", "twelfth", "thirteenth",
    "fourteenth", "fifteenth", "sixteenth", "seventeenth", "eighteenth",
    "nineteenth", "twentieth",
]


def esc(text):
    """Escape bare ampersands, leaving existing entities intact."""
    return re.sub(r"&(?!#?\w+;)", "&amp;", text)


def plain(text):
    """A field value as prose: no tags, no entities.

    Field values are HTML fragments — <em> and &amp; are written to survive
    into the markup. Structured data wants the sentence a person would read,
    so both come back out here.
    """
    return html.unescape(re.sub(r"<[^>]+>", "", text)).strip()


def anchor(word):
    """The id an entry is deep-linked by: promptwrought.com/#misask."""
    return re.sub(r"[^a-z0-9]+", "-", word.lower()).strip("-")


def para(indent, open_tag, text, close_tag):
    """One paragraph, wrapped the way the hand-written markup was."""
    return textwrap.fill(
        open_tag + esc(text) + close_tag,
        width=WIDTH,
        initial_indent=indent,
        subsequent_indent=indent + "  ",
        break_long_words=False,
        break_on_hyphens=False,
    )


def field(key, open_tag, text, close_tag):
    return "\n".join([
        '      <div class="field">',
        f'        <div class="field__k">{key}</div>',
        para("        ", open_tag, text, close_tag),
        "      </div>",
    ])


def article(issue):
    head = "\n".join([
        f'    <article class="word-entry" id="{anchor(issue["word"])}">',
        '      <div class="word-entry__head">',
        f'        <span class="word-entry__word">{esc(issue["word"])}</span>',
        f'        <span class="word-entry__pos">{esc(issue["pos"])}</span>',
        f'        <span class="word-entry__pron">{esc(issue["pron"])}</span>',
        f'        <span class="word-entry__meta"><span class="tag">{esc(issue["tag"])}</span></span>',
        "      </div>",
    ])
    return "\n\n".join([
        head,
        para("      ", '<p class="word-entry__def">', issue["definition"], "</p>"),
        "\n".join([
            field("Etymology", '<p class="field__v">', issue["etymology"], "</p>"),
            field("In use", '<p class="field__v"><cite>“', issue["in_use"], "”</cite></p>"),
            field("The case", '<p class="field__v">', issue["the_case"], "</p>"),
        ]),
    ]) + "\n    </article>"


def forthcoming(issues):
    nth = len(issues) + 1
    ordinal = ORDINALS[nth - 1] if nth <= len(ORDINALS) else "next"
    word = issues[0].get("next_word") if issues else None
    subject = f"The {ordinal} entry"
    if word:
        subject += f" — <em>{esc(word)}</em> —"
    return para(
        "    ",
        '<p class="forthcoming">',
        f"{subject} is being set. Subscribe below and it will arrive when it is ready, "
        "and not before.",
        "</p>",
    )


SET_ID = f"{SITE}/#lexicon"

SET_DESCRIPTION = ("Coined words for the craft of talking to machines — one a week, "
                   "with its definition, its roots, and the case for keeping it.")


def structured_data(issues):
    """schema.org DefinedTermSet — the lexicon, said again for machines.

    A coinage has no search volume on the day it is coined: nobody types a
    word they have not met. What a search engine can be told is that this
    page is a glossary and these are its entries, which is the question
    "what does <word> mean" answered before it is asked. Regenerated with
    the markup so the two cannot drift.
    """
    terms = []
    for issue in issues:
        term = {
            "@type": "DefinedTerm",
            "@id": f"{SITE}/#{anchor(issue['word'])}",
            "name": plain(issue["word"]),
            "description": plain(issue["definition"]),
            "inDefinedTermSet": SET_ID,
        }
        if issue.get("issueUrl"):
            term["sameAs"] = issue["issueUrl"]
        terms.append(term)

    payload = {
        "@context": "https://schema.org",
        "@type": "DefinedTermSet",
        "@id": SET_ID,
        "name": "The Promptwrought Lexicon",
        "description": SET_DESCRIPTION,
        "url": SET_ID,
        "inLanguage": "en",
        "hasDefinedTerm": terms,
    }

    body = json.dumps(payload, ensure_ascii=False, indent=2)
    # A literal </script> inside the JSON would close the tag early. No field
    # holds one today; escaping the sequence means none ever can.
    body = body.replace("</", "<\\/")
    body = textwrap.indent(body, "      ")
    return "\n".join([
        '    <script type="application/ld+json">',
        body,
        "    </script>",
    ])


def render(issues):
    """issues arrive newest first."""
    head = "\n".join([
        '    <div class="lexicon__head">',
        '      <h2 id="lexicon">The lexicon so far</h2>',
        f'      <p class="label">Nº {issues[0]["no"]:03d}</p>',
        "    </div>",
    ])
    blocks = ([head] + [article(i) for i in issues]
              + [forthcoming(issues), structured_data(issues)])
    return "\n\n".join(blocks)


# ══════════════════════════════════════════════════════════════════════════
#  calendar/words.js — the same issues, in the shape the tray reads
# ══════════════════════════════════════════════════════════════════════════

WORDS_HEADER = '''/* ══════════════════════════════════════════════════════════════════════════
   Promptwrought — the words, week by week

   GENERATED FILE — do not edit by hand. tools/build-lexicon.py writes it
   from issues/*.json. Edit the issue file and run the script; anything
   typed straight in here is overwritten without warning.

   One object per ISO week, for every year the run has reached: {years}.
   `year` and `week` are the ISO pair and `releaseDate` is that week's
   Tuesday. None of them ever changes, so each tray is built from them
   whether or not a word has been struck yet. app.js draws one tray per
   year.

   A slot with an empty `word` renders as blank — a week before the run
   began, or one that was skipped — or as sealed, a week still to come.
   app.js decides by comparing `releaseDate` with today.

       year         ISO year
       week         ISO week of that year, from 1 to 52 or 53
       issue        the issue number that week carries; 0 before the run
       releaseDate  the Tuesday of that week, YYYY-MM-DD
       word         the headword; empty until the issue ships
       pos          part of speech, written out — "noun", "noun & verb"
       definition   the sense line, as it reads on the site
       tag          the category chip, e.g. "Asking", "Keeping"
       note         optional editor's aside, shown under the definition
       issueUrl     link to the Substack issue; omitted if empty

   `definition` and `note` are HTML fragments, as in issues/*.json — <em>
   works. The rest are plain text.
   ══════════════════════════════════════════════════════════════════════════ */

const WORDS = [
'''


QUIET = False  # --status reports the same facts in a tidier form


def warn(message):
    if not QUIET:
        print(f"  warning: {message}", file=sys.stderr)


def release_date(number):
    """The Tuesday an issue goes out: one week after the issue before it."""
    return FIRST_RELEASE + timedelta(weeks=number - 1)


def release_moment(number):
    """The moment the issue actually reaches subscribers — date *and* time."""
    return datetime.combine(release_date(number), PUBLISH_TIME, tzinfo=PUBLISH_ZONE)


def slot_for(number):
    """(ISO year, ISO week) — which compartment, in which year's tray."""
    iso = release_date(number).isocalendar()
    return iso[0], iso[1]


def weeks_in(year):
    """52 or 53. 28 December is always in the last ISO week of its year."""
    return date(year, 12, 28).isocalendar()[1]


def years_reached(issues):
    """Every year that needs a tray, oldest first.

    It runs to the year of the *next* issue, so a new tray is there, sealed,
    before its first word goes out. It depends on the issue files alone and
    never on today's date: otherwise --check would start failing at new year
    with nobody having touched anything.
    """
    newest = max(i["no"] for i in issues)
    return range(slot_for(1)[0], slot_for(newest + 1)[0] + 1)


def current_moment():
    """Now, in the publication zone — the other half of every comparison.

    Both sides have to be aware, or Python refuses to compare them at all.
    """
    return datetime.now(PUBLISH_ZONE)


def human_gap(delta):
    """A timedelta as "11h 26m", for saying how long until something."""
    minutes = int(delta.total_seconds() // 60)
    days, minutes = divmod(minutes, 60 * 24)
    hours, minutes = divmod(minutes, 60)
    if days:
        return f"{days}d {hours}h"
    return f"{hours}h {minutes:02d}m"


def unpublished(issues):
    """Issues whose publication moment is still in the future, soonest first."""
    now = current_moment()
    pending = [i for i in issues if release_moment(i["no"]) > now]
    return sorted(pending, key=lambda i: i["no"])


# Everything an entry needs before it can render. issueUrl, note and
# next_word are left off deliberately — each is legitimately empty at some
# point. next_word may stay empty only on the newest issue; broken_chain()
# holds every other one to the word that followed it.
REQUIRED = ["word", "pos", "pron", "tag", "definition",
            "etymology", "in_use", "the_case"]

# seo_title and seo_description are deliberately not in REQUIRED. They are
# copy for Substack's own fields and reach neither generated output, so a
# missing one is a chore outstanding, never a reason to refuse to build.
# The limits are where Google truncates, not where it penalises.
SEO_TITLE_MAX = 60
SEO_DESC_MAX = 160


def incomplete(issues):
    """(issue, missing fields) for any issue still part-written."""
    found = []
    for issue in sorted(issues, key=lambda i: i["no"]):
        missing = [f for f in REQUIRED if not str(issue.get(f, "")).strip()]
        if missing:
            found.append((issue, missing))
    return found


def broken_chain(issues):
    """(issue, promised, actual) wherever an issue does not follow its tease.

    Every issue's closing line names the next word, and once the email has
    gone that promise is public and cannot be recalled. So issue N's
    next_word has to be issue N+1's word. This is the check that would have
    refused handfinish as Nº 010, when verifidget had already said
    ghostwrought.
    """
    by_no = {i["no"]: i for i in issues}   # the lookup table
    broken = []
    for issue in sorted(issues, key=lambda i: i["no"]):   # oldest first
        nxt = by_no.get(issue["no"] + 1)             # the issue one higher
        if nxt is None:
            continue                          # nothing to compare: move on
        promised = (issue.get("next_word") or "").strip().lower()
        actual = nxt.get("word", "").strip().lower()  # tidied the same way
        if promised != actual:
            broken.append((issue, promised or "nothing", actual))
    return broken


def expand_pos(pos, word):
    """"n. & v." becomes "noun & verb" — the calendar writes them out."""
    parts = []
    for token in pos.split("&"):
        token = token.strip()
        if not token:
            continue
        if token not in POS_WORDS:
            warn(f'{word}: no long form known for "{token}", used as written')
        parts.append(POS_WORDS.get(token, token))
    return " & ".join(parts)


def js_string(value):
    """A double-quoted JavaScript string literal."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def slot(year, week, issue):
    """One week's object. `issue` is None for a week with no word."""
    released = date.fromisocalendar(year, week, TUESDAY)
    # The number this week carries whether or not its word is set yet; weeks
    # before the run began have none.
    number = max(0, (released - FIRST_RELEASE).days // 7 + 1)

    fields = {"word": "", "pos": "", "definition": "",
              "tag": "", "note": "", "issueUrl": ""}

    if issue:
        fields["word"] = issue["word"]
        fields["pos"] = expand_pos(issue.get("pos", ""), issue["word"])
        fields["definition"] = issue["definition"]
        fields["tag"] = issue.get("tag", "")
        fields["note"] = issue.get("note", "")
        fields["issueUrl"] = issue.get("issueUrl", "")

        # Compared against the moment, not the day. On publication morning
        # the date has arrived and the email has not, which is exactly the
        # window a date-only check waves through.
        moment = release_moment(issue["no"])
        if moment > current_moment():
            warn(
                f'{issue["word"]} is not out until {moment:%a %d %b, %H:%M} — '
                f"{human_gap(moment - current_moment())} away. Writing the file "
                f"now is fine; pushing would beat the email."
            )

    lines = ["  {", f"    year: {year},", f"    week: {week},",
             f"    issue: {number},",
             f"    releaseDate: {js_string(released.isoformat())},"]
    lines += [f"    {name}: {js_string(value)}," for name, value in fields.items()]
    lines.append("  },")
    return "\n".join(lines)


def render_words(issues):
    """The whole of calendar/words.js — every week of every year, in order."""
    by_slot = {}
    for issue in issues:
        if issue["no"] < 1:
            sys.exit(f'{issue["word"]} is numbered {issue["no"]} — the run starts at 1')
        where = slot_for(issue["no"])
        if where in by_slot:
            sys.exit(
                f'two issue files both claim Nº {issue["no"]}: '
                f'{by_slot[where]["word"]} and {issue["word"]}'
            )
        by_slot[where] = issue

    years = years_reached(issues)
    header = WORDS_HEADER.format(years=", ".join(str(y) for y in years))
    body = "\n".join(slot(year, week, by_slot.get((year, week)))
                     for year in years
                     for week in range(1, weeks_in(year) + 1))
    return f"{header}{body}\n];\n"


def load_issues():
    issues = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(ISSUES.glob("*.json"))]
    if not issues:
        sys.exit(f"no issue files found in {ISSUES}")
    return sorted(issues, key=lambda i: i["no"], reverse=True)


def build_targets(issues):
    """(file, what it says now, what it should say) for each generated file."""
    current = INDEX.read_text(encoding="utf-8")
    if START not in current or END not in current:
        sys.exit(f"markers {START.strip()} / {END.strip()} not found in {INDEX}")
    before, rest = current.split(START, 1)
    _, after = rest.split(END, 1)
    return [
        (INDEX, current, f"{before}{START}\n{render(issues)}\n{END}{after}"),
        (WORDS_JS,
         WORDS_JS.read_text(encoding="utf-8") if WORDS_JS.exists() else "",
         render_words(issues)),
    ]


# ══════════════════════════════════════════════════════════════════════════
#  --new : start the next issue file, so the numbering is never guessed at
# ══════════════════════════════════════════════════════════════════════════

def do_new(word, issues):
    slug = re.sub(r"[^a-z0-9-]", "", word.strip().lower())
    if not slug:
        sys.exit("name the word: python3 tools/build-lexicon.py --new grainsense")

    number = max(i["no"] for i in issues) + 1

    path = ISSUES / f"{number:03d}-{slug}.json"
    if path.exists():
        sys.exit(f"{path.relative_to(ROOT).as_posix()} already exists — edit that.")

    skeleton = {
        "no": number,
        "word": slug,
        "pos": "",
        "pron": "\\  \\",
        "tag": "",
        "definition": "",
        "etymology": "",
        "in_use": "",
        "the_case": "",
        "issueUrl": f"https://promptwrought.substack.com/p/{slug}",
        "seo_title": "",
        "seo_description": "",
        "next_word": "",
    }
    path.write_text(json.dumps(skeleton, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")

    week = slot_for(number)[1]
    moment = release_moment(number)
    print(f"wrote {path.relative_to(ROOT).as_posix()}")
    print(f"  Nº {number:03d} · week {week:03d} · out {moment:%a %d %b %Y, %H:%M}")
    print()
    print("  Fill it in from Verbarium, then run the script with no arguments.")
    print("  The issueUrl is a guess from the pattern — check it against Substack.")
    print("  seo_title and seo_description are for Substack's own SEO fields;")
    print("  --seo prints them to paste, with their lengths.")


# ══════════════════════════════════════════════════════════════════════════
#  --status : the one command worth remembering
# ══════════════════════════════════════════════════════════════════════════

def do_status(issues):
    global QUIET
    QUIET = True  # the same facts appear below, more tidily

    now = current_moment()
    pending = unpublished(issues)
    pending_numbers = {i["no"] for i in pending}
    struck = [i for i in issues if i["no"] not in pending_numbers]
    stale = [p for p, was, wants in build_targets(issues) if was != wants]
    newest = max(issues, key=lambda i: i["no"])

    print()
    print("  Promptwrought")
    print()
    for year in years_reached(issues):
        count = sum(slot_for(i["no"])[0] == year for i in struck)
        print(f"  struck {year}    {count} of {weeks_in(year)}")

    if struck:
        last = max(struck, key=lambda i: i["no"])
        week = slot_for(last["no"])[1]
        print(f"  latest         Nº {last['no']:03d}  {last['word']:<15}"
              f"week {week:03d}   {release_date(last['no']):%a %d %b %Y}")

    if pending:
        for issue in pending:
            week = slot_for(issue["no"])[1]
            moment = release_moment(issue["no"])
            print(f"  in flight      Nº {issue['no']:03d}  {issue['word']:<15}"
                  f"week {week:03d}   out {moment:%a %d %b %Y, %H:%M}")
    else:
        number = newest["no"] + 1
        week = slot_for(number)[1]
        name = newest.get("next_word") or "not yet named"
        print(f"  next up        Nº {number:03d}  {name:<15}"
              f"week {week:03d}   {release_moment(number):%a %d %b %Y, %H:%M}")
        print(f"                 no file yet — --new {name}"
              if newest.get("next_word") else
              "                 no file yet — --new <word>")

    print()
    for issue, missing in incomplete(issues):
        print(f"  unfinished     Nº {issue['no']:03d} {issue['word']} — "
              f"{', '.join(missing)}")
    print(f"  generated      {'up to date' if not stale else 'STALE — run the script'}")

    if pending:
        moment = release_moment(pending[0]["no"])
        print(f"  safe to push   NO — {pending[0]['word']} is out in "
              f"{human_gap(moment - now)}")
    else:
        print("  safe to push   yes")
    print()


# ══════════════════════════════════════════════════════════════════════════
#  --ready : the backstop git push runs
# ══════════════════════════════════════════════════════════════════════════

def do_ready(issues):
    pending = unpublished(issues)
    if not pending:
        return

    now = current_moment()
    say = lambda line: print(line, file=sys.stderr)
    say("")
    say("  Push blocked — a word in this repo has not gone out yet:")
    say("")
    for issue in pending:
        moment = release_moment(issue["no"])
        say(f"    Nº {issue['no']:03d}  {issue['word']} — out "
            f"{moment:%a %d %b, %H:%M}, {human_gap(moment - now)} away")
    say("")
    say("  Pushing now puts it on promptwrought.com before subscribers get")
    say("  the email. Wait for the send, or override with:")
    say("")
    say("    git push --no-verify")
    say("")
    sys.exit(1)


# ══════════════════════════════════════════════════════════════════════════
#  --seo : the Substack fields, ready to paste
# ══════════════════════════════════════════════════════════════════════════

def do_seo(issues, want=None):
    """Print the SEO copy for one issue or all of them.

    Substack keeps its SEO title and description in its own editor, where
    nothing is versioned and nothing counts the characters. Holding the copy
    beside the word means it can be reviewed with the rest of the entry;
    printing it unwrapped means it can be selected and pasted in one go.
    """
    chosen = [i for i in reversed(issues)
              if want is None or i["word"] == want]
    if not chosen:
        sys.exit(f"no issue for {want!r} — try --status to see what there is.")

    for issue in chosen:
        print()
        print(f'  Nº {issue["no"]:03d}  {issue["word"]}')
        for label, key, limit in (("title", "seo_title", SEO_TITLE_MAX),
                                  ("description", "seo_description", SEO_DESC_MAX)):
            text = issue.get(key, "").strip()
            print()
            if not text:
                print(f"  SEO {label} — not written yet")
                continue
            over = " — over, Google will cut it" if len(text) > limit else ""
            print(f"  SEO {label}  {len(text)}/{limit}{over}")
            print(f"  {text}")
    print()


def main():
    args = sys.argv[1:]
    issues = load_issues()

    if "--new" in args:
        position = args.index("--new")
        do_new(args[position + 1] if len(args) > position + 1 else "", issues)
        return

    if "--status" in args:
        do_status(issues)
        return

    if "--ready" in args:
        do_ready(issues)
        return

    if "--seo" in args:
        position = args.index("--seo")
        word = args[position + 1] if len(args) > position + 1 else None
        do_seo(issues, word)
        return

    # A scaffolded file has the headword in it but nothing else. Generating
    # from it would put the word on both pages with an empty definition.
    part_written = incomplete(issues)
    if part_written:
        lines = ["nothing written — these issue files are not filled in yet:", ""]
        for issue, missing in part_written:
            lines.append(f"  Nº {issue['no']:03d} {issue['word']}: "
                         f"{', '.join(missing)}")
        lines += ["", "Fill them in from Verbarium and run this again."]
        sys.exit("\n".join(lines))

    # Each closing line has already told subscribers what comes next. An
    # issue that disagrees is the wrong word in the slot, or the right word
    # in the wrong slot, and neither should reach the site.
    broken = broken_chain(issues)
    if broken:
        lines = ["nothing written — an issue does not follow the one before it:", ""]
        for issue, promised, actual in broken:
            lines.append(f"  Nº {issue['no']:03d} {issue['word']} promised "
                         f"{promised}, but Nº {issue['no'] + 1:03d} is {actual}")
        lines += ["", "The sent email is the record: its \"Next week:\" line wins."]
        sys.exit("\n".join(lines))

    stale = [(path, wanted) for path, now, wanted in build_targets(issues)
             if now != wanted]
    summary = f"{len(issues)} issue(s), latest Nº {issues[0]['no']:03d}"

    if not stale:
        print(f"up to date — {summary}")
        return

    names = ", ".join(path.relative_to(ROOT).as_posix() for path, _ in stale)

    if "--check" in args:
        sys.exit(f"out of date: {names} — run: python3 tools/build-lexicon.py")

    for path, wanted in stale:
        path.write_text(wanted, encoding="utf-8")
    print(f"wrote {names} — {summary}")


if __name__ == "__main__":
    main()
