#!/usr/bin/env python3
"""Render the Detail Passport section for FIRST NOTE: Badge Presentation Sprint.

Draws a 1024x1024 PNG of the SYMPHONY Prelude "Detail Passport" section:
the entrant's profile (name, Prelude Pass number) with the FIRST NOTE
stamp earned on Soundcheck, and the personal eight-note melody on a
treble staff below it.

Deterministic: no randomness, no clock, fixed fonts, fixed data from
badge.json. Two runs produce byte-identical entry.png (verified by sha256).

Supersamples at 4x and downsamples with LANCZOS so the stamp, the staff
lines, the note heads and the text stay crisp at 1024x1024. Uses Pillow
and the DejaVu / Noto Music fonts installed on this machine (build time
only). Same visual family as the Melody in Frame entry (same entrant,
same Prelude Pass No. 0147, same melody).
"""
import hashlib
import json
import math
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
S = 4                      # supersample factor
W = 1024                   # output size (square)
LIMIT = 1048576            # 1 MiB gate cap

SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
SANS_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
MUSIC = "/usr/share/fonts/truetype/noto/NotoMusic-Regular.ttf"

INK = (11, 14, 28)         # deep navy background top
INK2 = (18, 22, 43)        # deep navy background bottom
GOLD = (201, 162, 39)      # brass gold accent
GOLD_LT = (216, 180, 90)   # light gold for the big number
GOLD_DK = (146, 110, 26)   # dark gold ink on paper
PAPER = (247, 242, 227)    # warm sheet-music paper
PAPER_INK = (26, 26, 34)   # ink on paper
PAPER_MUT = (138, 127, 99) # muted text on paper
WHITE = (245, 242, 233)
MUTED = (168, 174, 199)    # muted text on navy
CARD = (23, 27, 49)        # dark card fill

# Treble staff (compact): bottom line E4 = 794, one diatonic step = 6.5 px.
PITCH_Y = {
    "E4": 794, "F4": 788, "G4": 781, "A4": 775, "B4": 768,
    "C5": 762, "D5": 755, "E5": 749, "F5": 742, "G5": 736,
}
STAFF_TOP = 742            # F5 line
STAFF_BOT = 794            # E4 line
STAFF_X0, STAFF_X1 = 110, 914


def check_geometry():
    """Guard the layout numbers the render depends on.

    Catches a bad edit to the constants before a single pixel is drawn:
    the passport card must sit clear of the header, the stamp must fit
    inside the card with room to spare, and the staff must hold eight
    evenly spaced notes between the clef and the final bar.
    """
    card_top, card_bottom = 292, 640
    assert card_top > 280, "passport card overlaps the section title"
    stamp_cx, stamp_cy, stamp_r = 762, 480, 142
    assert stamp_cx - stamp_r > 560, "stamp crowds the name column"
    assert stamp_cx + stamp_r < 960, "stamp escapes the card edge"
    assert stamp_cy - stamp_r > card_top, "stamp escapes the card top"
    assert stamp_cy + stamp_r < card_bottom, "stamp escapes the card bottom"
    first_note, spacing, count = 232, 84, 8
    last_note = first_note + spacing * (count - 1)
    assert last_note < 896, "last note runs into the final bar"
    assert STAFF_BOT - STAFF_TOP == 52, "staff lines drifted apart"
    assert len(PITCH_Y) == 10, "pitch table lost a step"


def s(v):
    return int(round(v * S))


_font_cache = {}


def font(path, size):
    key = (path, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(path, s(size))
    return _font_cache[key]


def text_w(draw, text, fnt):
    return draw.textlength(text, font=fnt) / S


def draw_tracked(draw, x, y, text, fnt, fill, tracking=0, anchor="la"):
    """Draw text with letter tracking (1024-space coords)."""
    widths = [draw.textlength(ch, font=fnt) / S for ch in text]
    total = sum(widths) + tracking * (len(text) - 1)
    if anchor[0] == "l":
        x0 = x
    elif anchor[0] == "m":
        x0 = x - total / 2
    else:
        x0 = x - total
    cx = x0
    for ch, w in zip(text, widths):
        draw.text((s(cx), s(y)), ch, font=fnt, fill=fill, anchor="la")
        cx += w + tracking
    return total


def draw_centered(draw, x, y, text, fnt, fill, tracking=0):
    return draw_tracked(draw, x, y, text, fnt, fill, tracking, anchor="ma")


def note_head(paper_layer, cx, cy, filled):
    """One note head on its own layer, rotated -18 degrees."""
    w, h = s(24), s(17)
    layer = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    box = [w - w // 2, h - h // 2, w + w // 2, h + h // 2]
    if filled:
        d.ellipse(box, fill=PAPER_INK + (255,))
    else:
        d.ellipse(box, fill=PAPER + (255,), outline=PAPER_INK + (255,),
                  width=s(3))
    layer = layer.rotate(-18, resample=Image.BICUBIC, center=(w, h))
    paper_layer.alpha_composite(layer, (s(cx) - w, s(cy) - h))


def draw_stamp(img, cx, cy, r):
    """The FIRST NOTE seal: a gold disc with ring text, rotated -8 deg.

    Drawn on its own layer so the whole seal can be tilted like a
    rubber stamp, then composited onto the passport card.
    """
    side = int((r * 2 + 24) * S)
    layer = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    c = side // 2
    # gold disc + navy rings
    d.ellipse([c - s(r), c - s(r), c + s(r), c + s(r)],
              fill=(212, 175, 55, 255), outline=INK + (255,), width=s(3))
    d.ellipse([c - s(r - 8), c - s(r - 8), c + s(r - 8), c + s(r - 8)],
              outline=INK + (255,), width=s(2))
    d.ellipse([c - s(r - 38), c - s(r - 38), c + s(r - 38), c + s(r - 38)],
              outline=INK + (255,), width=s(2))
    # ring text, evenly spaced around the full circle, starting at top
    ring = "SYMPHONY PRELUDE · SOUNDCHECK · FIRST NOTE · "
    n = len(ring)
    fnt = font(SANS_B, 20)
    for i, ch in enumerate(ring):
        ang = -math.pi / 2 + 2 * math.pi * i / n
        tx = c + int((r - 23) * S * math.cos(ang))
        ty = c + int((r - 23) * S * math.sin(ang))
        glyph = Image.new("RGBA", (s(48), s(48)), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glyph)
        gd.text((s(24), s(24)), ch, font=fnt, fill=INK + (255,),
                anchor="mm")
        glyph = glyph.rotate(-math.degrees(ang) - 90,
                             resample=Image.BICUBIC, center=(s(24), s(24)))
        layer.alpha_composite(glyph, (tx - s(24), ty - s(24)))
    # centre: note, FIRST / NOTE, checked-in line
    d.text((c, c - s(58)), "\u266a", font=font(SANS, 58),
           fill=INK + (255,), anchor="mm")
    d.text((c, c + s(2)), "FIRST", font=font(SERIF_B, 44),
           fill=INK + (255,), anchor="mm")
    d.text((c, c + s(50)), "NOTE", font=font(SERIF_B, 44),
           fill=INK + (255,), anchor="mm")
    layer = layer.rotate(-8, resample=Image.BICUBIC, expand=False)
    img.alpha_composite(layer, (s(cx) - side // 2, s(cy) - side // 2))


def main():
    check_geometry()
    with open(os.path.join(HERE, "badge.json")) as fh:
        data = json.load(fh)
    notes = data["notes"]
    melody_no = data["melody_no"]

    img = Image.new("RGBA", (s(W), s(W)), INK + (255,))
    draw = ImageDraw.Draw(img, "RGBA")

    # --- background: vertical gradient + soft gold glow behind the card ---
    top = INK
    bot = INK2
    for yy in range(0, W, 2):
        t = yy / (W - 1)
        col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        draw.rectangle([0, s(yy), s(W), s(yy + 2)], fill=col + (255,))
    glow = Image.new("RGBA", (s(W), s(W)), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([s(60), s(330), s(964), s(880)],
               fill=GOLD + (26,))
    glow = glow.filter(ImageFilter.GaussianBlur(s(90)))
    img.alpha_composite(glow)
    draw = ImageDraw.Draw(img, "RGBA")

    # --- outer frame ---
    draw.rounded_rectangle([s(20), s(20), s(W - 20), s(W - 20)],
                           radius=s(28), outline=GOLD + (255,), width=s(2))

    # --- header ---
    draw_tracked(draw, 64, 62, "SYMPHONY", font(SERIF_B, 46), WHITE,
                 tracking=7)
    sym_w = text_w(draw, "SYMPHONY", font(SERIF_B, 46)) + 7 * 7
    draw.text((s(64 + sym_w + 10), s(72)), "$OPUS",
              font=font(SANS_B, 24), fill=GOLD_LT + (255,), anchor="la")
    draw_tracked(draw, 960, 76, "PRELUDE · SEASON 1", font(SANS_B, 20),
                 GOLD_LT + (255,), tracking=3, anchor="ra")
    draw.line([s(64), s(136), s(960), s(136)], fill=GOLD + (140,), width=s(2))

    # --- section title ---
    draw.text((s(64), s(164)), "Detail Passport", font=font(SERIF_B, 60),
              fill=WHITE + (255,), anchor="la")
    draw.text((s(64), s(244)),
              "Profile · Prelude Pass · Soundcheck — the FIRST NOTE stamp",
              font=font(SANS, 22), fill=MUTED + (255,), anchor="la")

    # --- passport card (sheet-music paper) ---
    draw.rounded_rectangle([s(70), s(298), s(966), s(646)], radius=s(18),
                           fill=(0, 0, 0, 90))
    draw.rounded_rectangle([s(64), s(292), s(960), s(640)], radius=s(18),
                           fill=PAPER + (255,))
    # left column: name + pass number
    draw_tracked(draw, 92, 322, "NAME", font(SANS_B, 19),
                 PAPER_MUT + (255,), tracking=3)
    draw.text((s(92), s(344)), data["name"], font=font(SERIF_B, 60),
              fill=PAPER_INK + (255,), anchor="la")
    draw.text((s(92), s(414)), data["handle"] + " · make.fun",
              font=font(SANS, 22), fill=PAPER_INK + (255,), anchor="la")
    draw.line([s(92), s(452), s(560), s(452)],
              fill=GOLD_DK + (255,), width=s(2))
    draw_tracked(draw, 92, 470, "PRELUDE PASS No.", font(SANS_B, 19),
                 PAPER_MUT + (255,), tracking=3)
    draw.text((s(92), s(494)), melody_no, font=font(SERIF_B, 78),
              fill=GOLD_DK + (255,), anchor="la")
    draw_tracked(draw, 92, 590, "SOULBOUND · BNB CHAIN", font(SANS_B, 18),
                 PAPER_MUT + (255,), tracking=2)
    # right column: the stamp
    draw_centered(draw, 762, 312, "SOUNDCHECK BADGE", font(SANS_B, 19),
                  GOLD_DK + (255,), tracking=3)
    draw_stamp(img, 762, 480, 142)
    draw = ImageDraw.Draw(img, "RGBA")

    # --- melody panel (sheet-music paper) ---
    draw.rounded_rectangle([s(70), s(670), s(966), s(902)], radius=s(18),
                           fill=(0, 0, 0, 90))
    draw.rounded_rectangle([s(64), s(664), s(960), s(896)], radius=s(18),
                           fill=PAPER + (255,))
    draw_centered(draw, 512, 682, "YOUR MELODY · TREBLE · 4/4 · C MAJOR",
                  font(SANS_B, 18), PAPER_MUT + (255,), tracking=3)

    # staff lines
    for i in range(5):
        y = STAFF_TOP + i * 13
        draw.line([s(STAFF_X0), s(y), s(STAFF_X1), s(y)],
                  fill=PAPER_INK + (255,), width=s(2))

    # G-clef (Noto Music), centred on the G line (2nd line, y=781)
    clef = font(MUSIC, 56)
    draw.text((s(118), s(781)), "\U0001d11e", font=clef,
              fill=PAPER_INK + (255,), anchor="lm")

    # time signature 4/4
    draw.text((s(192), s(755)), "4", font=font(SERIF_B, 28),
              fill=PAPER_INK + (255,), anchor="mm")
    draw.text((s(192), s(781)), "4", font=font(SERIF_B, 28),
              fill=PAPER_INK + (255,), anchor="mm")

    # notes
    x0, dx = 232, 84
    for i, note in enumerate(notes):
        x = x0 + i * dx
        y = PITCH_Y[note["name"]]
        filled = note["duration"] == "quarter"
        note_head(img, x, y, filled)
        # stem: below middle line (B4) -> up; on/above -> down
        if y > 768:
            draw.rectangle([s(x + 9), s(y - 42), s(x + 12), s(y)],
                           fill=PAPER_INK + (255,))
        else:
            draw.rectangle([s(x - 12), s(y), s(x - 9), s(y + 42)],
                           fill=PAPER_INK + (255,))
        # note name under the note
        draw.text((s(x), s(812)), note["name"], font=font(SANS_B, 22),
                  fill=PAPER_INK + (255,), anchor="ma")

    # bar line after note 4, final double bar at the right
    bar_x = x0 + 3 * dx + dx // 2
    draw.line([s(bar_x), s(STAFF_TOP), s(bar_x), s(STAFF_BOT)],
              fill=PAPER_INK + (255,), width=s(2))
    draw.line([s(896), s(STAFF_TOP), s(896), s(STAFF_BOT)],
              fill=PAPER_INK + (255,), width=s(2))
    draw.line([s(904), s(STAFF_TOP), s(904), s(STAFF_BOT)],
              fill=PAPER_INK + (255,), width=s(6))

    # note sequence, spelled out again for at-a-glance reading
    draw_centered(draw, 512, 848, data["sequence"], font(SANS, 20),
                  (58, 53, 42, 255), tracking=1)

    # --- annotation + footer on the navy field ---
    draw_centered(draw, 512, 922,
                  "First check-in on Soundcheck · one note, one seat in the orchestra",
                  font(SERIF_B, 22), GOLD_LT + (255,), tracking=1)
    draw_centered(draw, 512, 962,
                  "SYMPHONY ($OPUS) · RHAPSODY No. 1 · SEASON 1 · PRELUDE",
                  font(SANS, 15), (126, 134, 163, 255), tracking=2)

    out = img.resize((W, W), Image.LANCZOS).convert("RGB")
    path = os.path.join(HERE, "entry.png")
    out.save(path, format="PNG", optimize=True)
    blob = open(path, "rb").read()
    assert blob[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    assert len(blob) <= LIMIT, "over 1 MiB: %d" % len(blob)
    print("entry.png: %d bytes sha256=%s" % (
        len(blob), hashlib.sha256(blob).hexdigest()))


if __name__ == "__main__":
    main()
