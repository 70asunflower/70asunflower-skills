# -*- coding: utf-8 -*-
"""IEEE Transactions / INFOCOM style white-background fine line-art SVG engine.

Provides a restrained TikZ/Visio-like academic visual kit (zero AI card clutter):
- Two-hue palette: IEEE Steel Navy (#1B4F72) + Muted Crimson (#9B2226) + Neutral Slate
- 1px orthogonal frames, inline-titled dashed section frames, 45-deg hatch patterns
- Fine CAD-like vector domain icons (satellite, ground dish, chip, memory pages, optics, scope, clock, orbit)
- Native Times New Roman + SimSun serif body typography & sharp stealth TikZ arrowheads
- Direct SVG + 3.5x (~600 DPI) PNG export via resvg_py
"""
import html
import os
import resvg_py

WHITE = "#FFFFFF"
INK = "#111827"
DARK = "#1F2937"
GRAY = "#4B5563"
LIGHT_LINE = "#9CA3AF"
HAIRLINE = "#D1D5DB"
TINT_GRAY = "#F8F9FA"
TINT_BLUE = "#F0F5FA"
TINT_RED = "#FDF6F6"

BLUE = "#1B4F72"
BLUE_MID = "#2E6B9E"
RED = "#9B2226"

FONT_SERIF = "Times New Roman, SimSun, serif"
FONT_SANS = "Arial, Microsoft YaHei, SimHei, sans-serif"


def esc(s):
    return html.escape(str(s), quote=True)


def txt(x, y, s, size=18, color=INK, bold=False, anchor="middle", sans=False, italic=False):
    ff = FONT_SANS if sans else FONT_SERIF
    fw = ' font-weight="bold"' if bold else ""
    fs = ' font-style="italic"' if italic else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{ff}" font-size="{size}" '
            f'fill="{color}" text-anchor="{anchor}"{fw}{fs}>{esc(s)}</text>')


def box(x, y, w, h, lines, fill=WHITE, stroke=INK, sw=1.15, rx=2, dash="",
        title_color=INK, body_color=DARK, title_size=18.0, body_size=17.0,
        first_bold=True, align="middle", sans_title=True, gid=None):
    da = f' stroke-dasharray="{dash}"' if dash else ""
    gattr = f' id="box-{esc(gid)}"' if gid else ""
    out = [f'<g{gattr}><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
           f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{da}/>']
    if isinstance(lines, str):
        lines = [lines]
    lhs = [(title_size if (i == 0 and first_bold) else body_size) * 1.35 for i in range(len(lines))]
    cur = y + (h - sum(lhs)) / 2
    for i, ln in enumerate(lines):
        ist = (i == 0 and first_bold)
        sz = title_size if ist else body_size
        col = title_color if ist else body_color
        tx = x + w / 2 if align == "middle" else x + 12
        out.append(txt(tx, cur + lhs[i] * 0.74, ln, size=sz, color=col,
                       bold=ist, anchor=align, sans=(ist and sans_title)))
        cur += lhs[i]
    out.append('</g>')
    return "\n".join(out)


def section_frame(x, y, w, h, label, stroke=GRAY, fill="none", dash="5,3",
                  label_color=INK, label_bg=WHITE, gid=None):
    """Dashed/solid zone frame with clean inline top-left legend cutting the top edge."""
    est_w = sum(18 if ord(c) > 127 else 10.5 for c in label) + 14
    gattr = f' id="zone-{esc(gid)}"' if gid else ""
    return (
        f'<g{gattr}>'
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="1.05" stroke-dasharray="{dash}"/>'
        f'<rect x="{x + 12}" y="{y - 11}" width="{est_w:.1f}" height="22" fill="{label_bg}"/>'
        + txt(x + 19, y + 6, label, size=18, color=label_color, bold=True, anchor="start", sans=True)
        + '</g>'
    )


def icon_sat_cad(cx, cy, scale=1.0, angle=0, shadowed=False, failed=False):
    """1px CAD line-art satellite icon."""
    st = GRAY if shadowed else BLUE
    wf = "#E5E7EB" if shadowed else "#DCE8F2"
    wg = "#CBD5E1" if shadowed else "#9AB8D3"
    bf = "#F3F4F6" if shadowed else WHITE
    g = [f'<g transform="translate({cx:.1f},{cy:.1f}) rotate({angle}) scale({scale:.3f})">']
    for side in (-1, 1):
        wx = -58 if side == -1 else 16
        g.append(f'<rect x="{wx}" y="-14" width="42" height="28" fill="{wf}" stroke="{st}" stroke-width="1.15"/>')
        sx1, sx2 = (-16, -10) if side == -1 else (10, 16)
        g.append(f'<line x1="{sx1}" y1="0" x2="{sx2}" y2="0" stroke="{st}" stroke-width="1.5"/>')
        for gx in (wx + 10.5, wx + 21, wx + 31.5):
            g.append(f'<line x1="{gx:.1f}" y1="-14" x2="{gx:.1f}" y2="14" stroke="{wg}" stroke-width="0.75"/>')
        g.append(f'<line x1="{wx}" y1="-4.5" x2="{wx+42}" y2="-4.5" stroke="{wg}" stroke-width="0.75"/>')
        g.append(f'<line x1="{wx}" y1="4.5" x2="{wx+42}" y2="4.5" stroke="{wg}" stroke-width="0.75"/>')
    g.append(f'<rect x="-10" y="-17" width="20" height="34" rx="1.5" fill="{bf}" stroke="{st}" stroke-width="1.2"/>')
    g.append(f'<line x1="-10" y1="-6" x2="10" y2="-6" stroke="{st}" stroke-width="0.8"/>')
    g.append(f'<line x1="-10" y1="6" x2="10" y2="6" stroke="{st}" stroke-width="0.8"/>')
    g.append(f'<rect x="-5" y="-22" width="10" height="5" fill="{wf}" stroke="{st}" stroke-width="1.0"/>')
    g.append(f'<line x1="0" y1="-22" x2="0" y2="-29" stroke="{st}" stroke-width="1.1"/>')
    g.append(f'<circle cx="0" cy="-30" r="2.0" fill="{WHITE}" stroke="{st}" stroke-width="1.0"/>')
    g.append(f'<path d="M -7,17 Q 0,24 7,17" fill="none" stroke="{st}" stroke-width="1.1"/>')
    g.append(f'<line x1="0" y1="17" x2="0" y2="23" stroke="{st}" stroke-width="1.0"/>')
    if failed:
        g.append(f'<line x1="-16" y1="-16" x2="16" y2="16" stroke="{RED}" stroke-width="2.8"/>')
        g.append(f'<line x1="16" y1="-16" x2="-16" y2="16" stroke="{RED}" stroke-width="2.8"/>')
    g.append('</g>')
    return "\n".join(g)


def icon_ground_station(cx, cy, scale=1.0):
    """1px parabolic dish ground station."""
    return (
        f'<g transform="translate({cx:.1f},{cy:.1f}) scale({scale:.3f})">'
        f'<path d="M -38,24 Q 0,10 38,24" fill="{TINT_BLUE}" stroke="{BLUE}" stroke-width="1.2"/>'
        f'<path d="M -9,16 L -4,2 L 4,2 L 9,16 Z" fill="{WHITE}" stroke="{INK}" stroke-width="1.15"/>'
        f'<path d="M -18,-10 A 20,20 0 0,0 14,4 Z" fill="{TINT_BLUE}" stroke="{BLUE}" stroke-width="1.2"/>'
        f'<line x1="-2" y1="-3" x2="8" y2="-15" stroke="{BLUE}" stroke-width="1.1"/>'
        f'<circle cx="9" cy="-16" r="2.2" fill="{BLUE}"/>'
        f'<path d="M 14,-21 A 9,9 0 0,1 20,-13" fill="none" stroke="{GRAY}" stroke-width="1.0"/>'
        f'<path d="M 18,-25 A 14,14 0 0,1 26,-13" fill="none" stroke="{GRAY}" stroke-width="0.9"/>'
        f'</g>'
    )


def icon_chip_cad(cx, cy, scale=1.0, color=BLUE):
    pins = "".join(
        f'<line x1="{o}" y1="-19" x2="{o}" y2="-13" stroke="{color}" stroke-width="1.2"/>'
        f'<line x1="{o}" y1="13" x2="{o}" y2="19" stroke="{color}" stroke-width="1.2"/>'
        f'<line x1="-19" y1="{o}" x2="-13" y2="{o}" stroke="{color}" stroke-width="1.2"/>'
        f'<line x1="13" y1="{o}" x2="19" y2="{o}" stroke="{color}" stroke-width="1.2"/>'
        for o in (-9, 0, 9)
    )
    fill = TINT_RED if color == RED else TINT_BLUE
    return (
        f'<g transform="translate({cx:.1f},{cy:.1f}) scale({scale:.3f})">{pins}'
        f'<rect x="-13" y="-13" width="26" height="26" rx="1.5" fill="{fill}" stroke="{color}" stroke-width="1.25"/>'
        f'<rect x="-6" y="-6" width="12" height="12" fill="{WHITE}" stroke="{color}" stroke-width="1.0"/></g>'
    )


def icon_img_cad(cx, cy, scale=1.0):
    return (
        f'<g transform="translate({cx:.1f},{cy:.1f}) scale({scale:.3f})">'
        f'<rect x="-20" y="-15" width="40" height="30" rx="1.5" fill="{WHITE}" stroke="{BLUE}" stroke-width="1.2"/>'
        f'<circle cx="-9" cy="-5" r="3.2" fill="none" stroke="{BLUE}" stroke-width="1.1"/>'
        f'<path d="M -17,12 L -5,-2 L 4,7 L 10,0 L 17,12 Z" fill="{TINT_BLUE}" stroke="{BLUE}" stroke-width="1.0"/></g>'
    )


def icon_doc_cad(cx, cy, scale=1.0):
    return (
        f'<g transform="translate({cx:.1f},{cy:.1f}) scale({scale:.3f})">'
        f'<path d="M -12,-15 L 5,-15 L 12,-8 L 12,15 L -12,15 Z" fill="{WHITE}" stroke="{INK}" stroke-width="1.15"/>'
        f'<path d="M 5,-15 L 5,-8 L 12,-8" fill="{TINT_GRAY}" stroke="{INK}" stroke-width="1.0"/>'
        f'<line x1="-7" y1="-2" x2="7" y2="-2" stroke="{GRAY}" stroke-width="1.0"/>'
        f'<line x1="-7" y1="4" x2="7" y2="4" stroke="{GRAY}" stroke-width="1.0"/>'
        f'<line x1="-7" y1="10" x2="3" y2="10" stroke="{GRAY}" stroke-width="1.0"/></g>'
    )


def icon_cycle_cad(cx, cy, scale=1.0, color=BLUE):
    return (
        f'<g transform="translate({cx:.1f},{cy:.1f}) scale({scale:.3f})">'
        f'<path d="M -12,-4 A 13,13 0 0,1 11,-7" fill="none" stroke="{color}" stroke-width="1.6"/>'
        f'<polygon points="13,-12 14,-3 6,-6" fill="{color}"/>'
        f'<path d="M 12,4 A 13,13 0 0,1 -11,7" fill="none" stroke="{color}" stroke-width="1.6"/>'
        f'<polygon points="-13,12 -14,3 -6,6" fill="{color}"/></g>'
    )


def icon_kv_cad(cx, cy, old_n=3, new_n=3, scale=1.0):
    g = [f'<g transform="translate({cx:.1f},{cy:.1f}) scale({scale:.3f})">']
    for i in range(old_n):
        px = -64 + i * 20
        g.append(f'<rect x="{px}" y="-12" width="15" height="20" fill="{TINT_GRAY}" stroke="{GRAY}" stroke-width="1.0"/>')
        g.append(f'<line x1="{px+3}" y1="-5" x2="{px+12}" y2="-5" stroke="{LIGHT_LINE}" stroke-width="0.9"/>')
        g.append(f'<line x1="{px+3}" y1="1" x2="{px+10}" y2="1" stroke="{LIGHT_LINE}" stroke-width="0.9"/>')
    for i in range(new_n):
        px = 8 + i * 20
        g.append(f'<rect x="{px}" y="-12" width="15" height="20" fill="{TINT_BLUE}" stroke="{BLUE}" stroke-width="1.2"/>')
        g.append(f'<line x1="{px+3}" y1="-5" x2="{px+12}" y2="-5" stroke="{BLUE}" stroke-width="1.0"/>')
        g.append(f'<line x1="{px+3}" y1="1" x2="{px+10}" y2="1" stroke="{BLUE}" stroke-width="1.0"/>')
    g.append('</g>')
    return "\n".join(g)


def icon_orbit_cad(cx, cy, scale=1.0):
    return (
        f'<g transform="translate({cx:.1f},{cy:.1f}) scale({scale:.3f})">'
        f'<circle cx="0" cy="0" r="12" fill="{TINT_BLUE}" stroke="{BLUE}" stroke-width="1.15"/>'
        f'<ellipse cx="0" cy="0" rx="5.5" ry="12" fill="none" stroke="{BLUE_MID}" stroke-width="0.8"/>'
        f'<line x1="-12" y1="0" x2="12" y2="0" stroke="{BLUE_MID}" stroke-width="0.8"/>'
        f'<ellipse cx="0" cy="0" rx="20" ry="6.5" transform="rotate(-20)" fill="none" stroke="{INK}" stroke-width="1.05" stroke-dasharray="3,2"/>'
        f'<circle cx="17" cy="-6" r="2.6" fill="{BLUE}"/></g>'
    )


def icon_fso_cad(cx, cy, scale=1.0):
    return (
        f'<g transform="translate({cx:.1f},{cy:.1f}) scale({scale:.3f})">'
        f'<rect x="-32" y="-9" width="11" height="18" fill="{TINT_GRAY}" stroke="{INK}" stroke-width="1.15"/>'
        f'<path d="M -18,-11 Q -14,0 -18,11 Q -21,0 -18,-11 Z" fill="{TINT_BLUE}" stroke="{BLUE}" stroke-width="1.1"/>'
        f'<rect x="21" y="-9" width="11" height="18" fill="{TINT_GRAY}" stroke="{INK}" stroke-width="1.15"/>'
        f'<path d="M 18,-11 Q 21,0 18,11 Q 14,0 18,-11 Z" fill="{TINT_BLUE}" stroke="{BLUE}" stroke-width="1.1"/>'
        f'<line x1="-14" y1="0" x2="14" y2="0" stroke="{RED}" stroke-width="1.6"/>'
        f'<line x1="-14" y1="-2.5" x2="14" y2="-2.5" stroke="{RED}" stroke-width="0.5" stroke-dasharray="2,2"/>'
        f'<line x1="-14" y1="2.5" x2="14" y2="2.5" stroke="{RED}" stroke-width="0.5" stroke-dasharray="2,2"/></g>'
    )


def icon_scope_cad(cx, cy, scale=1.0):
    return (
        f'<g transform="translate({cx:.1f},{cy:.1f}) scale({scale:.3f})">'
        f'<rect x="-22" y="-12" width="44" height="24" rx="1.5" fill="{WHITE}" stroke="{INK}" stroke-width="1.15"/>'
        f'<path d="M -17,2 L -10,2 L -6,-7 L -1,7 L 4,-4 L 9,2 L 17,2" fill="none" stroke="{BLUE}" stroke-width="1.35"/></g>'
    )


def icon_clock_cad(cx, cy, scale=1.0):
    return (
        f'<g transform="translate({cx:.1f},{cy:.1f}) scale({scale:.3f})">'
        f'<circle cx="0" cy="0" r="12" fill="{WHITE}" stroke="{INK}" stroke-width="1.2"/>'
        f'<line x1="0" y1="0" x2="0" y2="-7" stroke="{INK}" stroke-width="1.2"/>'
        f'<line x1="0" y1="0" x2="5" y2="2.5" stroke="{INK}" stroke-width="1.2"/>'
        f'<circle cx="0" cy="0" r="1.4" fill="{INK}"/></g>'
    )


def render_ieee_svg(svg_body, w, h, name, out_dir, zoom=3.5):
    """Write editable vector SVG + high-DPI PNG (default 3.5x ~ 600 DPI at 150mm width)."""
    defs = f"""<defs>
      <pattern id="hatch-eclipse" width="8" height="8" patternTransform="rotate(45)" patternUnits="userSpaceOnUse">
        <line x1="0" y1="0" x2="0" y2="8" stroke="#D8DEE6" stroke-width="1.2"/>
      </pattern>
      <marker id="ak" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
        <path d="M 0 1.5 L 9.5 5 L 0 8.5 L 2.2 5 Z" fill="{INK}"/>
      </marker>
      <marker id="ab" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
        <path d="M 0 1.5 L 9.5 5 L 0 8.5 L 2.2 5 Z" fill="{BLUE}"/>
      </marker>
      <marker id="ar" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
        <path d="M 0 1.5 L 9.5 5 L 0 8.5 L 2.2 5 Z" fill="{RED}"/>
      </marker>
      <marker id="ag" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
        <path d="M 0 1.5 L 9.5 5 L 0 8.5 L 2.2 5 Z" fill="{GRAY}"/>
      </marker>
    </defs>"""
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" font-family="{FONT_SERIF}">'
        f'<rect width="{w}" height="{h}" fill="{WHITE}"/>{defs}\n'
        + svg_body + "\n</svg>\n"
    )
    os.makedirs(out_dir, exist_ok=True)
    sp = os.path.join(out_dir, f"{name}.svg")
    pp = os.path.join(out_dir, f"{name}.png")
    with open(sp, "w", encoding="utf-8") as f:
        f.write(svg)
    png = resvg_py.svg_to_bytes(
        svg_string=svg, zoom=zoom,
        font_family="SimSun", serif_family="SimSun", sans_serif_family="Microsoft YaHei"
    )
    with open(pp, "wb") as f:
        f.write(png)
    return sp, pp
