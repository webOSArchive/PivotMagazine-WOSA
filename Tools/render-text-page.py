#!/usr/bin/env python3
"""
Render a markdown text page into portrait + landscape background JPGs, with
body text flowing around an optional circular image (e.g. a moon).

Content pages in this magazine are static images (text is baked in), so this
is the authoring path for them: write markdown, render, drop the JPGs into
{lang}/pageN/images/.

Markdown (kept deliberately small):
    # Title                  the big light headline
    short line directly after it   subtitle (blue; up to 35 words, no blank line between)
    ## Subheading            a section heading (an image can be attached, see below)
    blank-line separated     paragraphs (text right under a heading starts the section)
    *italic*  **bold**       inline styles
Straight quotes/apostrophes are curled automatically.

Layout: portrait = one column, landscape = two columns. Figures (images)
are placed at fixed boxes and the text flows around them -- both sides of
a figure in the middle of a column, or the gutter in landscape. The body font
size is the largest that fits everything; the script errors if none does.

Figures come from either --image (one circular image, centred: the moon) or
--spec FIG.json:
    {"figures": [
      {"src": "path.jpg",              # repo-root-relative or absolute
       "crop": [x, y, w, h],           # optional source crop
       "shape": "rect" | "circle",     # circle masks to an ellipse + wraps round
       "pad": 14,                      # text clearance around it
       "feather_top": 0,               # fade the top edge into the page (px)
       "frame": false,                 # thin grey border (for screenshots/cards)
       "shadow": false,                # soft drop shadow
       "label": "text",                # small caption centred under the figure
       "portrait":  {"box": [x, y, w, h], "crop": [x, y, w, h]},   # crop optional here too
       "landscape": {"box": [x, y, w, h]}}   # omit an orientation to skip it
    ],
     "section_figures": [{"src": "a.png", "mask": "circle"}, ...],   # optional
     "section_fig_height": {"portrait": 100, "landscape": 88}}
section_figures: one image per ## heading, in order. Each sits at the edge of
its column beside the heading (portrait alternates right, left, right) with
the section text wrapping round it. mask "circle" clips a square image (e.g.
a logo on black) to a circle.

Requires Pillow (pip install pillow). Fonts are macOS system fonts.

Usage (from the PivotMagazine-WOSA repo root):
    python3 Tools/render-text-page.py --md Issues/2026-Winter/staging/page1/page1.md \\
        --image Issues/2026-Winter/staging/MoonOnly.png \\
        --out Issues/2026-Winter/en/page1/images \\
        --issue "Winter 2026" --section "The Letter" --date "DECEMBER 2026" --page 1
"""
import argparse
import json
import math
import pathlib
import re
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

REPO_ROOT = pathlib.Path(__file__).parent.parent.resolve()
BASKERVILLE = '/System/Library/Fonts/Supplemental/Baskerville.ttc'
AVENIR = '/System/Library/Fonts/Avenir Next.ttc'
BODY_IDX = {'r': 0, 'b': 1, 'i': 2, 'bi': 3}
S = 2                       # supersample factor; downsampled at the end
BLUE = (11, 61, 122)
INK = (30, 30, 30)
GREY = (120, 120, 120)
MIN_SEGMENT = 90            # don't bother putting text in slivers narrower than this


def font(path, idx, size):
    return ImageFont.truetype(path, int(round(size * S)), index=idx)


def curl(t):
    t = t.replace(' -- ', ' \u2013 ')
    t = re.sub(r'(^|[\s(\[\u2013\u2014])"', '\\1\u201c', t)
    t = t.replace('"', '\u201d')
    t = re.sub(r"(^|[\s(\[\u2013\u2014])'", '\\1\u2018', t)
    return t.replace("'", '\u2019')


def parse(md):
    """-> (title, subtitle, items); item = ('p', [(word, style, glue)]) or ('h', text)."""
    title, subtitle, items = '', '', []
    md = re.sub(r'\n(?=#{1,2} )', '\n\n', md)      # a heading always starts its own block
    blocks = [b.strip() for b in re.split(r'\n\s*\n', md.strip()) if b.strip()]
    for b in blocks:
        lines = [l.strip() for l in b.split('\n')]
        head = lines[0]
        if head.startswith('# ') or head.startswith('## '):
            text = curl(head.lstrip('#').strip())
            if head.startswith('# '):
                title = text
                # a short line right under the title is the subtitle; a long one is body text
                if len(lines) > 1 and len(lines[1].split()) <= 35:
                    subtitle = curl(lines[1])
                    lines = lines[1:]
            else:
                items.append(('h', text))
            lines = lines[1:]
            if lines:
                items.append(('p', inline(curl(' '.join(lines)))))
            continue
        items.append(('p', inline(curl(' '.join(lines)))))
    return title, subtitle, items


def inline(text):
    """-> [(word, style, glue)]; glue=True means no space before this word
    (e.g. the comma right after a **bold** name)."""
    toks = []
    prev_open = False                     # previous piece ended without whitespace
    for part in re.split(r'(\*\*.+?\*\*|\*.+?\*)', text):
        if not part:
            continue
        style, raw = 'r', part
        if part.startswith('**') and part.endswith('**') and len(part) > 4:
            style, raw = 'b', part[2:-2]
        elif part.startswith('*') and part.endswith('*') and len(part) > 2:
            style, raw = 'i', part[1:-1]
        words = raw.split()
        for i, w in enumerate(words):
            glue = i == 0 and prev_open and not raw[0].isspace()
            toks.append((w, style, glue))
        prev_open = bool(words) and not raw[-1].isspace()
    return toks


def wrap(text, f, width):
    lines, cur = [], ''
    for w in text.split():
        trial = (cur + ' ' + w).strip()
        if f.getlength(trial) / S <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    return lines + ([cur] if cur else [])


def blocked(y, lh, obstacles):
    """x-intervals covered by obstacles within the line band [y, y+lh]."""
    out = []
    for o in obstacles:
        if o[0] == 'circle':
            _, cx, cy, r = o
            dy = 0 if y <= cy <= y + lh else min(abs(y - cy), abs(y + lh - cy))
            if dy < r:
                half = math.sqrt(r * r - dy * dy)
                out.append((cx - half, cx + half))
        else:
            _, x0, y0, x1, y1 = o
            if y + lh > y0 and y < y1:
                out.append((x0, x1))
    return out


def layout(items, columns, top, bottom, size, obstacles, sfigs, orient):
    """Greedy flow. -> (placed [(x,y,word,style)], figs [(x,y,w,h,idx)], leftover, lh)."""
    fonts = {k: font(BASKERVILLE, i, size) for k, i in BODY_IDX.items()}
    lh = round(size * 1.3)
    gap = round(size * 0.75)
    hh = round(size * 1.75)
    space = fonts['r'].getlength(' ') / S
    wlen = lambda w, s: fonts[s].getlength(w) / S

    obstacles = list(obstacles)
    queue = [[k, list(v) if k == 'p' else v] for k, v in items]
    placed, figs = [], []
    qi, hcount = 0, 0
    new_para = True
    for cx, cw in columns:
        y = top
        first = True
        fig_bottom = 0
        while y + lh <= bottom and qi < len(queue):
            kind, body = queue[qi]
            if kind == 'h':
                if not first:
                    y += round(gap * 1.4)
                y = max(y, fig_bottom)
                if y + hh + 2 * lh > bottom:
                    break                                   # no room: heading moves to next column
                x0 = cx
                if hcount < len(sfigs):
                    sf = sfigs[hcount]
                    fh = sf['h'][orient]
                    fw = round(fh * sf['aspect'])
                    left_side = orient == 'portrait' and hcount % 2 == 1
                    fx = cx if left_side else cx + cw - fw
                    figs.append((fx, y, fw, fh, hcount))
                    obstacles.append(('rect', fx - 16, y - 2, fx + fw + 16, y + fh + 14))
                    fig_bottom = y + fh + 14
                    if left_side:
                        x0 = fx + fw + 16
                placed.append((x0, y, body, 'h'))
                y += hh
                hcount += 1
                qi += 1
                first, new_para = False, False
                continue
            if new_para and not first:
                y += gap
                if y + lh > bottom:
                    break
            first = False
            segs = [(cx, cx + cw)]
            for b in blocked(y, lh, obstacles):
                segs = [(a, min(c, b[0])) for a, c in segs if a < b[0]] + \
                       [(max(a, b[1]), c) for a, c in segs if c > b[1]]
            segs.sort()
            segs = [(a, c) for a, c in segs if c - a >= MIN_SEGMENT]
            for a, c in segs:
                x = a
                while body:
                    w, s, g = body[0]
                    ww = wlen(w, s)
                    gx = x - space if g and x > a else x      # glued: no space before
                    if gx + ww > c + 0.01:
                        break
                    placed.append((gx, y, w, s))
                    x = gx + ww + space
                    body.pop(0)
                if not body:
                    break
            if not body:
                qi += 1
                new_para = True
            else:
                new_para = False
            y += lh
    left = sum(len(v) if k == 'p' else 1 for k, v in queue[qi:])
    return placed, figs, left, lh


def background(W, H):
    img = Image.new('RGB', (W * S, H * S), 'white')
    px = ImageDraw.Draw(img)
    top, bot = 255, 230
    for y in range(H * S):
        v = int(top + (bot - top) * (y / (H * S)))
        px.line([(0, y), (W * S, y)], fill=(v, v, v))
    return img


def render(W, H, orient, md, args, icon):
    title, subtitle, items = md
    img = background(W, H)
    d = ImageDraw.Draw(img)
    X = lambda v: int(round(v * S))

    # header strip (the hamburger icon is the page-header tap target in the layout)
    if icon:
        img.paste(icon, (X(12), X(10)))
    hf, hb = font(AVENIR, 7, 14), font(AVENIR, 2, 14)
    x = 52 if icon else 52  # same left margin as the body either way
    d.text((X(x), X(26)), 'Pivot', font=hb, fill=(70, 70, 70), anchor='ls')
    x += hb.getlength('Pivot') / S
    for seg in (args.issue, args.section):
        if seg:
            d.text((X(x + 6), X(26)), '/', font=hf, fill=GREY, anchor='ls')
            d.text((X(x + 18), X(26)), seg, font=hf, fill=GREY, anchor='ls')
            x += 18 + hf.getlength(seg) / S
    right = f'{args.date}  /  Page {args.page}' if args.date else f'Page {args.page}'
    d.text((X(W - 46), X(26)), right, font=hf, fill=GREY, anchor='rs')

    margin = 52
    y = 62
    tf = font(AVENIR, 10, 56)
    d.text((X(margin), X(y + 52)), title, font=tf, fill=(20, 20, 20), anchor='ls')
    y += 68
    sf = font(AVENIR, 7, 19)
    for line in wrap(subtitle, sf, W - 2 * margin):
        d.text((X(margin), X(y + 19)), line, font=sf, fill=BLUE, anchor='ls')
        y += 25
    top, bottom = y + 22, H - 26

    if orient == 'portrait':
        columns = [(margin, W - 2 * margin)]
    else:
        gut = 44
        cw = (W - 2 * margin - gut) / 2
        columns = [(margin, cw), (margin + cw + gut, cw)]

    obstacles, drawn, labels = [], [], []
    for fig in args.figures:
        spec = fig.get(orient)
        if not spec:
            continue
        if 'size' in spec:      # centred in the body area (the --image shorthand)
            fw = fh = spec['size']
            fx, fy = W / 2 - fw / 2, top + (bottom - top) * args.moon_y - fh / 2
        else:
            fx, fy, fw, fh = spec['box']
        pad = fig.get('pad', 14)
        im = Image.open(REPO_ROOT / fig['src']).convert('RGBA')
        crop = spec.get('crop') or fig.get('crop')     # per-orientation crop wins
        if crop:
            cx0, cy0, cw0, ch0 = crop
            im = im.crop((cx0, cy0, cx0 + cw0, cy0 + ch0))
        elif fig.get('shape') == 'circle' and im.getchannel('A').getbbox():
            im = im.crop(im.getchannel('A').getbbox())
        im = im.resize((X(fw), X(fh)), Image.LANCZOS)
        ft = fig.get('feather_top', 0)
        if ft:
            mask = Image.new('L', im.size, 255)
            md = ImageDraw.Draw(mask)
            for i in range(X(ft)):
                md.line([(0, i), (im.width, i)], fill=int(255 * i / X(ft)))
            im.putalpha(Image.composite(im.getchannel('A'), Image.new('L', im.size, 0), mask))
        if fig.get('frame'):
            ImageDraw.Draw(im).rectangle([0, 0, im.width - 1, im.height - 1], outline=(185, 185, 185, 255), width=S)
        drawn.append((fx, fy, im, bool(fig.get('shadow'))))
        if fig.get('label'):
            labels.append((fx + fw / 2, fy + fh + 17, fig['label']))
            fh += 24                                   # reserve room for the caption
        if fig.get('shape') == 'circle':
            obstacles.append(('circle', fx + fw / 2, fy + fh / 2, fw / 2 + pad))
        else:
            obstacles.append(('rect', fx - pad, fy - pad, fx + fw + pad, fy + fh + pad))

    sfigs = []
    for sf in args.section_figures:
        im = Image.open(REPO_ROOT / sf['src']).convert('RGBA')
        if sf.get('mask') == 'circle':
            m = Image.new('L', im.size, 0)
            ImageDraw.Draw(m).ellipse([im.width * 0.012, im.height * 0.012, im.width * 0.988, im.height * 0.988], fill=255)
            m = m.filter(ImageFilter.GaussianBlur(1.2))
            im.putalpha(Image.composite(im.getchannel('A'), Image.new('L', im.size, 0), m))
        sfigs.append({'im': im, 'aspect': im.width / im.height, 'h': args.section_fig_height})
    for size in range(args.max_size, args.min_size - 1, -1):
        placed, figs, left, lh = layout(items, columns, top, bottom, size, obstacles, sfigs, orient)
        if left == 0:
            break
    else:
        sys.exit(f'Error: text does not fit {orient} even at {args.min_size}px '
                 f'({left} words left over) -- shorten it or shrink the images')

    for fx, fy, im, shadow in drawn:
        if shadow:
            m = Image.new('L', (im.width + X(24), im.height + X(24)), 0)
            m.paste(im.getchannel('A'), (X(12), X(12)))
            m = m.filter(ImageFilter.GaussianBlur(X(4))).point(lambda v: int(v * 0.35))
            img.paste((0, 0, 0), (X(fx) - X(12), X(fy) - X(12) + X(2)), m)
        img.paste(im, (X(fx), X(fy)), im)
    for fx, fy, fw, fh, idx in figs:
        im = sfigs[idx]['im'].resize((X(fw), X(fh)), Image.LANCZOS)
        img.paste(im, (X(fx), X(fy)), im)
    lf = font(AVENIR, 7, 13)
    for lx, ly, lt in labels:
        d.text((X(lx), X(ly)), lt, font=lf, fill=(80, 80, 80), anchor='ms')
    fonts = {k: font(BASKERVILLE, i, size) for k, i in BODY_IDX.items()}
    hfont = font(AVENIR, 2, size * 1.25)
    for x, y, w, s in placed:
        if s == 'h':
            d.text((X(x), X(y + size * 1.3)), w, font=hfont, fill=BLUE, anchor='ls')
        else:
            d.text((X(x), X(y + size)), w, font=fonts[s], fill=INK, anchor='ls')
    print(f'  {orient}: {W}x{H}, body {size}px/{lh}px, {len(placed)} words')
    return img.resize((W, H), Image.LANCZOS)


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--md', required=True)
    p.add_argument('--out', required=True, help='directory for portrait-bg.jpg / landscape-bg.jpg')
    p.add_argument('--image', help='circular image (transparent PNG) centred in the body, text flows round it')
    p.add_argument('--spec', help='JSON file describing figures (see above)')
    p.add_argument('--moon-size', default='270,250', help='diameter px: portrait,landscape (default 270,250)')
    p.add_argument('--moon-y', type=float, default=0.5, help='vertical position within body, 0-1 (default 0.5)')
    p.add_argument('--issue', default='', help='header: issue name')
    p.add_argument('--section', default='', help='header: section name')
    p.add_argument('--date', default='', help='header: date, top right')
    p.add_argument('--page', type=int, default=1)
    p.add_argument('--icon-from', default='Issues/2011/en/page1/images/portrait-bg.jpg',
                   help='JPG to lift the header menu icon from')
    p.add_argument('--no-icon', action='store_true', help='omit the header menu icon (issues without a table of contents)')
    p.add_argument('--max-size', type=int, default=22)
    p.add_argument('--min-size', type=int, default=15)
    p.add_argument('--quality', type=int, default=82)
    args = p.parse_args()
    a, b = (int(v) for v in args.moon_size.split(','))
    args.moon_size = {'portrait': a, 'landscape': b}

    args.figures, args.section_figures = [], []
    args.section_fig_height = {'portrait': 100, 'landscape': 88}
    if args.spec:
        spec = json.loads(pathlib.Path(args.spec).read_text())
        args.figures = spec.get('figures', [])
        args.section_figures = spec.get('section_figures', [])
        args.section_fig_height.update(spec.get('section_fig_height', {}))
    elif args.image:
        args.figures = [{'src': args.image, 'shape': 'circle', 'pad': 16,
                         'portrait': {'size': args.moon_size['portrait']},
                         'landscape': {'size': args.moon_size['landscape']}}]
    md = parse(pathlib.Path(args.md).read_text(encoding='utf-8'))
    icon = None
    src = REPO_ROOT / args.icon_from
    if src.is_file() and not args.no_icon:
        icon = Image.open(src).convert('RGB').crop((12, 10, 44, 42)).resize((32 * S, 32 * S), Image.LANCZOS)

    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for orient, (W, H) in (('portrait', (768, 947)), ('landscape', (1024, 691))):
        img = render(W, H, orient, md, args, icon)
        path = out / f'{orient}-bg.jpg'
        img.save(path, quality=args.quality, optimize=True, progressive=False)
        print(f'  wrote {path} ({path.stat().st_size // 1024} KB)')


if __name__ == '__main__':
    main()
