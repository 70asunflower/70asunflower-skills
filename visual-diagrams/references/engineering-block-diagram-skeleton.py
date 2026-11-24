"""工程框图骨架：Python 手写 SVG，白底印刷风。

用法：python engineering-block-diagram-skeleton.py <输出目录>
装有 resvg_py 时同时输出 3 倍分辨率 PNG；没装只输出 SVG。
内置布局检查（文字超框、文字重叠、文字压框线），退出码 = 问题数，问题数必须为 0 才交付。
复制本文件，改 KINDS 与图函数，就是新项目的出图脚本。规范见同目录 engineering-block-diagrams.md。
"""

import os
import sys
from xml.sax.saxutils import escape

try:
    import resvg_py
except ImportError:  # 没有 resvg_py 时只输出 SVG
    resvg_py = None

_FONT_CANDIDATES = [r'C:\Windows\Fonts\msyh.ttc',
                    '/usr/share/fonts/cjkuni-uming/uming.ttc',
                    r'C:\Windows\Fonts\simsun.ttc']
FONT_FILES = [p for p in _FONT_CANDIDATES if os.path.exists(p)]
FONT_FAMILY = "Microsoft YaHei, 'AR PL UMing CN', SimSun, sans-serif"

INK = '#2b2b2b'     # 文字
LINE = '#4a4a4a'    # 普通线
ACC = '#2b4a6f'     # 全图唯一强调色（藏蓝）
GFILL = '#f3f3f1'   # 分组底色
GFILL2 = '#e9edf2'  # 强调分组底色
WHITE = '#ffffff'

# 线型语义表：全图线型收敛在这里，新增线型先进表再画
KINDS = {
    'pwr':  dict(stroke=INK, width=2.6, dash=None, name='功率供电'),
    'hi':   dict(stroke=ACC, width=2.0, dash=None, name='高速链路'),
    'eth':  dict(stroke=ACC, width=2.0, dash='7 3', name='以太网 / 光纤'),
    'sig':  dict(stroke=LINE, width=1.1, dash=None, name='低速总线'),
    'ctl':  dict(stroke=LINE, width=1.1, dash='4 3', name='电平控制'),
    'ext':  dict(stroke=INK, width=1.4, dash=None, name='对外接口'),
    'flow': dict(stroke=LINE, width=1.3, dash=None, name='流程'),
}


def tw(s, fs):
    """文字宽度估算：CJK 与全角 1em，ASCII 0.5em。"""
    return sum(0.5 if ord(ch) < 0x2000 else 1.0 for ch in s) * fs


class Fig:
    def __init__(self, title, note=None):
        self.title, self.note = title, note
        self.el = []        # (z, svg) 按 z 序输出
        self.tboxes = []    # 文字包围盒 (x0,y0,x1,y1,文字,所属框id)
        self.boxes = {}     # id -> (x,y,w,h)
        self.rects = []     # 全部矩形 (x,y,w,h,id)
        self.wires = []     # 折线点列
        self.used_kinds = []
        self.warn = []

    # ---------- 基本元素
    def text(self, x, y, s, fs=11, anchor='start', weight='normal', fill=INK, owner=None, z=5):
        if not s:
            return
        w = tw(s, fs)
        x0 = x if anchor == 'start' else (x - w / 2 if anchor == 'middle' else x - w)
        self.el.append((z, f'<text x="{x:.1f}" y="{y:.1f}" font-size="{fs}" text-anchor="{anchor}" '
                           f'font-weight="{weight}" fill="{fill}">{escape(s)}</text>'))
        self.tboxes.append((x0, y - fs * 0.88, x0 + w, y + fs * 0.22, s, owner))

    def rect(self, x, y, w, h, fill=WHITE, stroke=LINE, sw=1.0, dash=None, rx=2, z=1, rid=None):
        d = f' stroke-dasharray="{dash}"' if dash else ''
        self.el.append((z, f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" '
                           f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>'))
        self.rects.append((x, y, w, h, rid))

    def group(self, x, y, w, h, label, fill=GFILL, dash='5 3', fs=12):
        """分组虚线框（电源域、功能域），文字属框外。"""
        self.rect(x, y, w, h, fill=fill, stroke='#8a8a8a', sw=1.0, dash=dash, z=0, rid=None)
        if label:
            self.text(x + 8, y + fs + 4, label, fs=fs, weight='bold', fill='#555555', owner='group:' + label)

    def _fit(self, s, fs, w, bid):
        if tw(s, fs) > w - 8:
            self.warn.append(f'[{self.title}] 框 {bid} 文字过宽：{s}（{tw(s, fs):.0f} > {w - 8:.0f}）')

    def box(self, bid, x, y, w, h, title, lines=(), fs=11, tfs=12.5, fill=WHITE, stroke=LINE, sw=1.2,
            accent=False, align='middle', z=2):
        """框：标题加若干行，行数自动排版。文字过宽、超出底边都会记入检查。"""
        if accent:
            stroke, sw = ACC, 1.8
        self.rect(x, y, w, h, fill=fill, stroke=stroke, sw=sw, z=z, rid=bid)
        self.boxes[bid] = (x, y, w, h)
        lines = list(lines)
        cy = y + tfs + 7
        if title:
            self._fit(title, tfs, w, bid)
            self.text(x + w / 2, cy, title, fs=tfs, anchor='middle', weight='bold',
                      fill=ACC if accent else INK, owner=bid, z=z + 3)
            cy += tfs * 1.25 + 2
        for ln in lines:
            self._fit(ln, fs, w, bid)
            if align == 'middle':
                self.text(x + w / 2, cy + fs * 0.2, ln, fs=fs, anchor='middle', owner=bid, z=z + 3)
            else:
                self.text(x + 8, cy + fs * 0.2, ln, fs=fs, owner=bid, z=z + 3)
            cy += fs * 1.35
        if cy - fs * 0.9 > y + h + 1:
            self.warn.append(f'[{self.title}] 框 {bid} 文字超出底边 {cy - (y + h):.0f}px')

    # ---------- 锚点与连线
    def p(self, bid, side, f=0.5, d=0):
        """框锚点：side 取 N/S/E/W，f 为边上的比例，d 为向外偏移。"""
        x, y, w, h = self.boxes[bid]
        return {'N': (x + w * f, y - d), 'S': (x + w * f, y + h + d),
                'W': (x - d, y + h * f), 'E': (x + w + d, y + h * f)}[side]

    def wire(self, pts, kind='sig', label=None, arrow='end', lfs=10, z=3):
        """折线连线；label 自动标在最长段中点，白底防压线。arrow 取 end/start/both/None。"""
        k = KINDS[kind]
        if kind not in self.used_kinds:
            self.used_kinds.append(kind)
        d = 'M ' + ' L '.join(f'{x:.1f} {y:.1f}' for x, y in pts)
        dash = f' stroke-dasharray="{k["dash"]}"' if k['dash'] else ''
        ms = ''
        if arrow in ('end', 'both'):
            ms += f' marker-end="url(#ar-{kind})"'
        if arrow in ('start', 'both'):
            ms += f' marker-start="url(#as-{kind})"'
        self.el.append((z, f'<path d="{d}" fill="none" stroke="{k["stroke"]}" stroke-width="{k["width"]}"'
                           f' stroke-linejoin="miter"{dash}{ms}/>'))
        self.wires.append(pts)
        if label:
            best, seg = -1, 0
            for i in range(len(pts) - 1):
                L = abs(pts[i + 1][0] - pts[i][0]) + abs(pts[i + 1][1] - pts[i][1])
                if L > best:
                    best, seg = L, i
            (x0, y0), (x1, y1) = pts[seg], pts[seg + 1]
            self.label((x0 + x1) / 2, (y0 + y1) / 2, label, fs=lfs)

    def wire_h(self, pts, kind='sig', **kw):
        """带白色宽底衬的连线：后画的线在交叉处形成跨线断口。"""
        k = KINDS[kind]
        d = 'M ' + ' L '.join(f'{x:.1f} {y:.1f}' for x, y in pts)
        self.el.append((kw.get('z', 3), f'<path d="{d}" fill="none" stroke="#ffffff" '
                                        f'stroke-width="{k["width"] + 5}"/>'))
        self.wire(pts, kind, **kw)

    def label(self, x, y, s, fs=10, fill=INK, z=6):
        w = tw(s, fs)
        self.el.append((z, f'<rect x="{x - w / 2 - 2:.1f}" y="{y - fs * 0.92:.1f}" width="{w + 4:.1f}" '
                           f'height="{fs * 1.18:.1f}" fill="{WHITE}" fill-opacity="0.92"/>'))
        self.text(x, y, s, fs=fs, anchor='middle', fill=fill, owner='label', z=z + 1)

    def legend(self, x, y, cols=3, colw=300):
        """图例：由实际用到的线型自动生成，不手写。"""
        items = [(k, KINDS[k]['name']) for k in self.used_kinds]
        rows = (len(items) + cols - 1) // cols
        w, h = cols * colw + 16, rows * 20 + 30
        self.rect(x, y, w, h, fill=WHITE, stroke='#9a9a9a', sw=0.8, z=0)
        self.text(x + 8, y + 16, '图例', fs=11, weight='bold')
        for i, (k, name) in enumerate(items):
            cx, cy = x + 10 + (i % cols) * colw, y + 34 + (i // cols) * 20
            kk = KINDS[k]
            dash = f' stroke-dasharray="{kk["dash"]}"' if kk['dash'] else ''
            self.el.append((4, f'<line x1="{cx}" y1="{cy - 4}" x2="{cx + 46}" y2="{cy - 4}" '
                               f'stroke="{kk["stroke"]}" stroke-width="{kk["width"]}"{dash} '
                               f'marker-end="url(#ar-{k})"/>'))
            self.text(cx + 56, cy, name, fs=10.5)

    # ---------- 检查与输出
    def check(self):
        """布局检查：文字重叠、文字压别的框边线。超框在 box/_fit 里记。"""
        tb = self.tboxes
        for i in range(len(tb)):
            for j in range(i + 1, len(tb)):
                a, b = tb[i], tb[j]
                if a[0] < b[2] - 0.5 and b[0] < a[2] - 0.5 and a[1] < b[3] - 0.5 and b[1] < a[3] - 0.5:
                    self.warn.append(f'[{self.title}] 文字重叠：「{a[4]}」与「{b[4]}」')
        for (x, y, w, h, rid) in self.rects:
            for t in tb:
                if rid is not None and t[5] == rid:
                    continue
                x0, y0, x1, y1 = t[:4]
                if x0 < x + w and x1 > x and y0 < y + h and y1 > y:
                    if not (x0 >= x and x1 <= x + w and y0 >= y and y1 <= y + h):
                        self.warn.append(f'[{self.title}] 文字「{t[4]}」压在框 {rid} 边线上')
        return self.warn

    def render(self, svg_path, png_path, margin=14, zoom=3, show_title=True):
        """按内容外包围盒自动收紧画布（贴边 14px），写 SVG；有 resvg_py 再写 zoom 倍 PNG。"""
        xs, ys = [], []
        for (x, y, w, h, _) in self.rects:
            xs += [x, x + w]; ys += [y, y + h]
        for t in self.tboxes:
            xs += [t[0], t[2]]; ys += [t[1], t[3]]
        for pts in self.wires:
            for (x, y) in pts:
                xs.append(x); ys.append(y)
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        th = 30 if show_title else 0
        title_el = (f'<text x="{x0:.1f}" y="{y0 - 12:.1f}" font-size="16" font-weight="bold" fill="{INK}">'
                    f'{escape(self.title)}</text>') if show_title else ''
        y0 -= th
        if show_title:
            x1 = max(x1, x0 + tw(self.title, 16))
        vx, vy = x0 - margin, y0 - margin
        vw, vh = x1 - x0 + 2 * margin, y1 - y0 + 2 * margin
        body = '\n'.join(s for _, s in sorted(self.el, key=lambda e: e[0]))
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vx:.1f} {vy:.1f} {vw:.1f} {vh:.1f}" '
               f'width="{vw:.0f}" height="{vh:.0f}" font-family="{FONT_FAMILY}">\n'
               f'<rect x="{vx:.1f}" y="{vy:.1f}" width="{vw:.1f}" height="{vh:.1f}" fill="#ffffff"/>\n'
               f'{self._defs()}\n{title_el}\n{body}\n</svg>')
        with open(svg_path, 'w', encoding='utf-8') as fh:
            fh.write(svg)
        if resvg_py is not None and png_path:
            png = resvg_py.svg_to_bytes(svg_string=svg, font_files=FONT_FILES, zoom=int(zoom))
            with open(png_path, 'wb') as fh:
                fh.write(bytes(png))

    def _defs(self):
        out = ['<defs>']
        for k, v in KINDS.items():
            out.append(f'<marker id="ar-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                       f'markerUnits="userSpaceOnUse" orient="auto"><path d="M0,1 L10,5 L0,9 z" fill="{v["stroke"]}"/></marker>')
            out.append(f'<marker id="as-{k}" viewBox="0 0 10 10" refX="1" refY="5" markerWidth="7" markerHeight="7" '
                       f'markerUnits="userSpaceOnUse" orient="auto"><path d="M10,1 L0,5 L10,9 z" fill="{v["stroke"]}"/></marker>')
        out.append('</defs>')
        return '\n'.join(out)


def demo():
    """示例：一次电源 + 控制器带三路通道。复制本函数改成自己的图，登记进 FIGURES。"""
    f = Fig('示例 一控三框图')
    f.box('src', 40, 20, 150, 56, '一次电源', ['42 V 输入'])
    f.box('ctl', 40, 130, 180, 80, '控制器', ['状态机', '看门狗'], accent=True)
    f.box('host', -170, 124, 150, 92, '上位机', ['指令、遥测'], fill=GFILL2)
    for i, name in enumerate(('通道 A', '通道 B', '通道 C')):
        f.box(f'ch{i}', 340, 40 + i * 92, 170, 64, name, ['电源、遥测'])
    f.wire([f.p('host', 'E'), f.p('ctl', 'W')], 'ext', label='EX-01 指令')
    f.wire([f.p('src', 'S'), f.p('ctl', 'N')], 'pwr', label='供电')
    for i in range(3):
        yy = 72 + i * 92
        f.wire([f.p('ctl', 'E'), (280, 170), (280, yy), f.p(f'ch{i}', 'W')], 'ctl')
    f.legend(40, 380, cols=3, colw=210)
    return f


FIGURES = [
    ('demo_一控三', 'demo'),
]


def main(out_dir='.', zoom=3):
    os.makedirs(out_dir, exist_ok=True)
    total = 0
    for name, fn in FIGURES:
        f = globals()[fn]()
        warns = f.check()
        total += len(warns)
        for w in warns:
            print(w)
        f.render(os.path.join(out_dir, name + '.svg'), os.path.join(out_dir, name + '.png'), zoom=zoom)
        print('已生成', name)
    print('布局检查问题数：', total)
    sys.exit(1 if total else 0)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '.')
