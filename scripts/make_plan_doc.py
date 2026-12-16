"""Build a simple, friendly Word doc: who does what, and in what order.

Plain language on purpose — this is a page three friends will actually read, not a
project-management artifact. Styling: dark headings, roomy spacing, callout boxes,
and a "say this in five seconds" summary per phase.

    python scripts/make_plan_doc.py
"""

from __future__ import annotations

import pathlib

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

# The document intentionally contains long prose strings; wrapping them would make
# the generated document source harder to read.
# ruff: noqa: E501

OUT = pathlib.Path(__file__).resolve().parents[1] / "CounterShift - Who Does What.docx"

INK = RGBColor(0x1A, 0x1F, 0x2B)  # near-black for headings
BODY = RGBColor(0x2A, 0x31, 0x40)
MUTED = RGBColor(0x6B, 0x74, 0x85)
ACCENT = RGBColor(0xB8, 0x3A, 0x5E)  # the game's boss-pink, used sparingly
TEAL = RGBColor(0x0E, 0x7A, 0x74)

SIMRA = RGBColor(0xC2, 0x4B, 0x6E)
HAMZA = RGBColor(0x2F, 0x6E, 0xA8)
SHEHRYAR = RGBColor(0x7A, 0x5A, 0x1E)

FONT = "Calibri"


# ---------------------------------------------------------------- helpers
def shade(cell, hex_color: str) -> None:
    el = OxmlElement("w:shd")
    el.set(qn("w:val"), "clear")
    el.set(qn("w:fill"), hex_color)
    cell._tc.get_or_add_tcPr().append(el)


def cell_margins(cell, top=80, bottom=80, left=120, right=120) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for tag, val in (("top", top), ("start", left), ("bottom", bottom), ("end", right)):
        el = OxmlElement(f"w:{tag}")
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tc_pr.append(mar)


def no_borders(table) -> None:
    tbl = table._tbl
    tbl_pr = tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "nil")
        borders.append(el)
    tbl_pr.append(borders)


def para(
    doc,
    text="",
    size=11,
    color=BODY,
    bold=False,
    italic=False,
    space_before=0,
    space_after=6,
    font=FONT,
    align=None,
    indent=None,
):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    if indent:
        p.paragraph_format.left_indent = Inches(indent)
    if align:
        p.alignment = align
    if text:
        r = p.add_run(text)
        r.font.size = Pt(size)
        r.font.color.rgb = color
        r.bold = bold
        r.italic = italic
        r.font.name = font
    return p


def rich(doc, chunks, size=11, space_before=0, space_after=6, indent=None):
    """chunks = [(text, color, bold), ...]"""
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    if indent:
        p.paragraph_format.left_indent = Inches(indent)
    for text, color, bold in chunks:
        r = p.add_run(text)
        r.font.size = Pt(size)
        r.font.color.rgb = color
        r.bold = bold
        r.font.name = FONT
    return p


def heading(doc, text, size=17, color=INK, space_before=18, space_after=4):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.font.color.rgb = color
    r.bold = True
    r.font.name = FONT
    return p


def rule(doc, color="D8DCE4"):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(10)
    p_pr = p._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), color)
    borders.append(bottom)
    p_pr.append(borders)


def callout(doc, title, body, fill="F3F1EC", bar="B83A5E", title_color=ACCENT):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    no_borders(t)
    cell = t.cell(0, 0)
    cell.width = Inches(6.4)
    shade(cell, fill)
    cell_margins(cell, 140, 140, 160, 160)
    cell.paragraphs[0].text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(3)
    r = p.add_run(title)
    r.bold = True
    r.font.size = Pt(10.5)
    r.font.color.rgb = title_color
    r.font.name = FONT
    p2 = cell.add_paragraph()
    p2.paragraph_format.space_after = Pt(0)
    r2 = p2.add_run(body)
    r2.font.size = Pt(10.5)
    r2.font.color.rgb = BODY
    r2.font.name = FONT
    para(doc, "", size=4, space_after=2)
    return t


def table(doc, header, rows, widths, header_fill="1A1F2B", font_size=10):
    t = doc.add_table(rows=1, cols=len(header))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.width = Inches(widths[i])
        shade(c, header_fill)
        cell_margins(c, 90, 90, 110, 110)
        p = c.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(font_size)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        r.font.name = FONT
    for idx, row in enumerate(rows):
        cells = t.add_row().cells
        fill = "F7F8FA" if idx % 2 == 0 else "FFFFFF"
        for i, val in enumerate(row):
            c = cells[i]
            c.width = Inches(widths[i])
            shade(c, fill)
            cell_margins(c, 80, 80, 110, 110)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            if isinstance(val, tuple):  # (text, color, bold)
                text, color, bold = val
            else:
                text, color, bold = val, BODY, False
            r = p.add_run(text)
            r.font.size = Pt(font_size)
            r.font.color.rgb = color
            r.bold = bold
            r.font.name = FONT
    return t


# ---------------------------------------------------------------- build
def build() -> pathlib.Path:
    doc = Document()

    # page setup
    for s in doc.sections:
        s.top_margin = Inches(0.9)
        s.bottom_margin = Inches(0.9)
        s.left_margin = Inches(1.0)
        s.right_margin = Inches(1.0)

    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(11)
    normal.font.color.rgb = BODY
    normal.paragraph_format.line_spacing = 1.15

    # ---------------- title
    para(doc, "CounterShift", size=30, color=INK, bold=True, space_after=0)
    para(doc, "Who does what, and in what order.", size=13, color=MUTED, space_after=14)
    rule(doc)

    rich(
        doc,
        [
            ("The game, in one line: ", INK, True),
            (
                "a boss that watches how you fight and switches its strategy to counter you.",
                BODY,
                False,
            ),
        ],
        space_after=4,
    )
    rich(
        doc,
        [
            ("This page: ", INK, True),
            ("who builds which part, and the order we build it in. That's it.", BODY, False),
        ],
        space_after=16,
    )

    # ---------------- the split
    heading(doc, "The split", space_before=0)
    para(
        doc,
        "Three people, three separate chunks of the code. You mostly won't step on each "
        "other's files — that's the whole point of the split.",
        space_after=10,
    )

    table(
        doc,
        ["", "Who", "What they build", "The folders"],
        [
            [
                (("1", INK, True)),
                ("Simra", SIMRA, True),
                (
                    "The fight itself — arena, player, boss, the four boss modes, health, damage, and how it all looks on screen.",
                    BODY,
                    False,
                ),
                ("core/, entities/, combat/, render/", MUTED, False),
            ],
            [
                (("2", INK, True)),
                ("Hamza", HAMZA, True),
                (
                    "The watching part — recording what the player does, turning it into numbers, and the AI that guesses your style.",
                    BODY,
                    False,
                ),
                ("telemetry/, modeling/, play/bots.py", MUTED, False),
            ],
            [
                (("3", INK, True)),
                ("Shehryar", SHEHRYAR, True),
                (
                    "The thinking part — the boss's brain. Which mode to pick, how it learns, plus all the testing and graphs.",
                    BODY,
                    False,
                ),
                ("policy/, evaluation/, scripts/", MUTED, False),
            ],
        ],
        widths=[0.3, 0.9, 3.9, 1.5],
    )

    para(doc, "", size=6, space_after=4)
    callout(
        doc,
        "Whoever is free, helps.",
        "The split is about who owns a piece, not who's allowed to touch it. All three of you "
        "should play the game and give feedback constantly — that's the most useful thing anyone "
        "can do early on.",
    )

    # ---------------- order of work
    heading(doc, "The order we build it in")
    para(
        doc,
        "Eight steps. Each one ends with something you can actually run and show. "
        "Nothing is 'we'll see it at the end'.",
        space_after=10,
    )

    phases = [
        (
            "STEP 1",
            "Get it running",
            "Simra",
            "Config reading, the timer, random numbers, the arena box, some basic maths (distance, "
            "direction, moving toward a point).",
            "The engine turns over. Nothing to look at yet, but everything else stands on this.",
        ),
        (
            "STEP 2",
            "A fight you can play",
            "Simra",
            "Player (move, attack, dodge), the boss with all four modes, damage, and the screen that "
            "draws it.",
            "You can sit down and fight it. This is the big one — and the first checkpoint.",
        ),
        (
            "STEP 3",
            "Record what happens",
            "Hamza",
            "The 6-second memory of what the player is doing, turned into 10 numbers "
            "(distance, attack rate, dodge rate, and so on). Saved to a file per fight.",
            "One fight writes out a spreadsheet we can actually read.",
        ),
        (
            "STEP 4",
            "Practice dummies",
            "Hamza",
            "The bots: a rusher, a kiter, a camper, a random mover. They play the game for us, the "
            "same way every time.",
            "We can test without needing a human sitting there.",
        ),
        (
            "STEP 5",
            "Guess the style",
            "Hamza",
            "Turn those 10 numbers into 'aggressive / defensive / hit-and-run', with a bit of smoothing "
            "so it doesn't flicker. Shows up on screen.",
            "The game can now tell you what kind of player you are.",
        ),
        (
            "STEP 6",
            "The boss reacts",
            "Shehryar",
            "The simple version first: if aggressive → shield, if defensive → ranged, if hit-and-run → "
            "slam. No learning yet.",
            "THE MOMENT IT'S REAL. An adaptive boss exists. This is demo #1.",
        ),
        (
            "STEP 7",
            "The boss learns",
            "Shehryar",
            "Instead of fixed rules, let the boss figure out from experience which mode works best "
            "against each style — and remember between fights.",
            "You can watch it get better over 20 fights. This is the clip for the presentation.",
        ),
        (
            "STEP 8",
            "Prove it works",
            "Shehryar + Hamza",
            "Run hundreds of fights with no graphics, compare the dumb boss vs the smart boss, and make "
            "the graphs. Hamza handles how accurate the style guessing is.",
            "The numbers and charts that go in the report.",
        ),
    ]

    for tag, title, owner, work, done_when in phases:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(1)
        r = p.add_run(f"{tag}   ")
        r.font.size = Pt(9)
        r.bold = True
        r.font.color.rgb = MUTED
        r.font.name = FONT
        r2 = p.add_run(title)
        r2.font.size = Pt(13)
        r2.bold = True
        r2.font.color.rgb = INK
        r2.font.name = FONT
        r3 = p.add_run(f"    · {owner}")
        r3.font.size = Pt(10)
        r3.bold = True
        owner_color = {"Simra": SIMRA, "Hamza": HAMZA, "Shehryar": SHEHRYAR}.get(
            owner.split(" +")[0], MUTED
        )
        r3.font.color.rgb = owner_color
        r3.font.name = FONT

        para(doc, work, size=10.5, space_after=3)
        rich(doc, [("Done when: ", TEAL, True), (done_when, TEAL, False)], size=10, space_after=2)

    # ---------------- what each person does over time
    doc.add_page_break()
    heading(doc, "Each person, week to week", space_before=0)
    para(
        doc,
        "Same thing as above, just read sideways — so nobody has a week where they're "
        "waiting on someone else.",
        space_after=10,
    )

    table(
        doc,
        ["", "Simra", "Hamza", "Shehryar"],
        [
            [
                ("Wk 1", MUTED, True),
                ("The engine: config, timers, arena, maths", BODY, False),
                ("Waiting — reads up on the feature numbers, plays with test data", BODY, False),
                ("Waiting — reads the bonding/bandit notes, sketches the rules table", BODY, False),
            ],
            [
                ("Wk 2", MUTED, True),
                ("Player + boss modes + damage", BODY, False),
                ("Starts the recording layer (Step 3)", BODY, False),
                ("Helps test the boss modes; starts the write-up outline", BODY, False),
            ],
            [
                ("Wk 3", MUTED, True),
                ("The look: screen, health bars, telegraphs, the feel", BODY, False),
                ("Bots (Step 4) + the style guesser (Step 5)", BODY, False),
                ("Rules-based boss (Step 6)", BODY, False),
            ],
            [
                ("Wk 4", MUTED, True),
                ("Polish + plays it and fixes what feels unfair", BODY, False),
                ("Makes the practice data + checks the guesser's accuracy", BODY, False),
                ("Learning boss: bandit, then Q-learning (Step 7)", BODY, False),
            ],
            [
                ("Wk 5", MUTED, True),
                ("Demo video + screenshots for the report", BODY, False),
                ("Accuracy graphs", BODY, False),
                ("The big test run + graphs (Step 8)", BODY, False),
            ],
            [
                ("Wk 6", MUTED, True),
                ("Report sections: game + visuals", BODY, False),
                ("Report sections: features + style guessing", BODY, False),
                ("Report sections: learning + results", BODY, False),
            ],
        ],
        widths=[0.6, 1.95, 1.95, 1.95],
        font_size=9,
    )

    para(doc, "", size=6, space_after=4)
    callout(
        doc,
        "The one rule about waiting",
        "Nobody sits idle for a whole week. If your main task is blocked, there's always "
        "something next to it — reading, testing someone else's part, or writing the bit of "
        "the report that goes with it.",
        fill="EEF3F8",
        bar="2F6EA8",
        title_color=HAMZA,
    )

    # ---------------- simple version of the plan
    heading(doc, "If someone asks for the whole plan in 10 seconds")
    callout(
        doc,
        "Say this:",
        "Simra builds the game and makes it feel good. Hamza builds the part that watches the "
        "player and works out their style. Shehryar builds the boss's brain and proves it works. "
        "We do it in eight steps, and by step 6 we already have something worth showing.",
        fill="FBF4F6",
        bar="B83A5E",
    )

    # ---------------- where things might go wrong
    heading(doc, "Three things to keep an eye on")
    for n, (t, b) in enumerate(
        [
            (
                "The fight has to be fun on its own.",
                "Before any AI goes in, someone outside Simra's part should play it. If the fight is boring "
                "or unfair, no clever boss will save it. This is the first checkpoint and it's non-negotiable.",
            ),
            (
                "Don't overfit to the bots.",
                "Our bots play perfectly and always react on time. A real person doesn't. So: give the bots "
                "human reaction delays, mix two styles together, and always check accuracy on players the "
                "guesser hasn't seen.",
            ),
            (
                "If the smart boss isn't better than the simple one, that's fine.",
                "Honestly. 'The simple rules beat the learning version, and here's why' is a genuinely good "
                "result. Just don't quietly leave it out — that's the one thing that would make the report weak.",
            ),
        ],
        start=1,
    ):
        rich(doc, [(f"{n}.  ", ACCENT, True), (t, INK, True)], size=10.5, space_after=2)
        para(doc, b, size=10, color=BODY, space_after=10, indent=0.25)

    # ---------------- kickoff
    heading(doc, "Before we start coding, we should agree on five small things")
    para(
        doc,
        "Each takes about five minutes. They only matter because changing them later means "
        "redoing work — so better to pick now. My suggestion is in brackets; argue if you "
        "disagree, none of them are a big deal.",
        space_after=10,
    )

    for q, a in [
        (
            "When you dodge, are you completely safe for that moment?",
            "Full safety (current setting). Simple to understand, and the cooldown stops people spamming it.",
        ),
        (
            "Should the boss pause between switching modes?",
            "Only after the big moves (slam, shield). Straight between chase and ranged, so it doesn't feel laggy.",
        ),
        (
            "What do we show on screen about the player's style?",
            "Plain words — 'attacking a lot, staying close' — with the raw numbers hidden behind F1.",
        ),
        (
            "Is the boss allowed to say 'I don't know' yet?",
            "Yes. It just chases until it's sure. Better than guessing wrong and punishing you for nothing.",
        ),
        (
            "Can the boss change its mind halfway through an attack?",
            "Yes, but it has to restart the warning. You always get your warning — that's the deal.",
        ),
    ]:
        rich(doc, [("·  ", MUTED, True), (q, INK, True)], size=10.5, space_after=1)
        para(doc, a, size=10, color=MUTED, space_after=8, indent=0.25)

    rule(doc)
    para(
        doc,
        "That's it. Repo's up, folders are laid out, and step 1 can start whenever.",
        size=10,
        color=MUTED,
        italic=True,
        space_after=0,
    )

    doc.save(OUT)
    return OUT


if __name__ == "__main__":
    path = build()
    print(f"wrote {path.name} ({path.stat().st_size / 1024:.0f} KB)")
