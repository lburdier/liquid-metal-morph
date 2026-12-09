"""Writes the animated diagrams of the documentation: docs/img/{usage,control,timeline}-{en,fr}.svg.
They are plain SVG files animated with CSS and SMIL, with no script, so they play on GitHub and on any web page.
The numbers are the add-on's own (see liquid_metal_morph/core.py): clock of 240 ticks, Shape Near 1.35, Shape Far 2.75.
Usage: python docs/make_diagrams.py"""
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "img")
INK, BG = "#f4f4f2", "#0a0a0a"
FONT = "'Instrument Sans',system-ui,-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"
CLOCK, DROPS_IN, FRONT = 240, (16, 66), (58, 204)
SHAPE_RADIUS, NEAR, FAR, SQUEEZE = 1.09, 1.35, 2.75, 0.24

TEXT = {
    "en": dict(
        usage_alt="The four steps: pick the target, Create Liquid Metal, Add Studio, render with Cycles",
        steps=["Pick the target", "Create Liquid Metal", "Add Studio", "Render with Cycles"], shape="Heart",
        control_alt="The control empty: matter closer than Shape Near is in place, matter beyond Shape Far stays in the blob",
        empty="Control empty", legend=["in place", "on its way", "in the blob"],
        timeline_alt="The timing between Start and Start + Duration: the droplets arrive, the metal pours, the shape is settled",
        phases=["droplets arrive", "the metal pours", "settled shape"], end="Start + Duration",
        install_alt="Install in three steps: download the zip as it is, drop it onto the Blender window, press N and open the Liquid tab",
        install=["Download the zip as it is", "Drop it onto the Blender window", "Press N, open the Liquid tab"],
        other="or Edit > Preferences > Get Extensions > Install from Disk", window="Blender window", installed="Installed"),
    "fr": dict(
        usage_alt="Les quatre étapes : choisir la cible, Create Liquid Metal, Add Studio, rendre avec Cycles",
        steps=["Choisir la cible", "Create Liquid Metal", "Add Studio", "Rendre avec Cycles"], shape="Coeur",
        control_alt="L'objet de contrôle : la matière plus proche que Shape Near est en place, celle au-delà de Shape Far reste dans la goutte",
        empty="Objet de contrôle", legend=["en place", "en chemin", "dans la goutte"],
        timeline_alt="Le déroulé entre Start et Start + Duration : les gouttes arrivent, le métal coule, la forme est figée",
        phases=["les gouttes arrivent", "le métal coule", "forme figée"], end="Start + Duration",
        install_alt="L'installation en trois étapes : télécharger le zip tel quel, le glisser dans la fenêtre de Blender, appuyer sur N et ouvrir l'onglet Liquid",
        install=["Téléchargez le zip tel quel", "Glissez-le dans la fenêtre de Blender", "Touche N, onglet Liquid"],
        other="ou Edit > Preferences > Get Extensions > Install from Disk", window="Fenêtre de Blender", installed="Installé"),
}


def heart(cx, cy, radius, n):
    """n points of a heart outline, centred on (cx, cy), at most `radius` away from it. Starts at the dip, clockwise."""
    raw = []
    for i in range(n):
        t = 2 * math.pi * i / n
        raw.append((16 * math.sin(t) ** 3, 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)))
    ys = [y for _, y in raw]
    mid = (min(ys) + max(ys)) / 2
    k = radius / max(math.hypot(x, y - mid) for x, y in raw)
    return [(cx + x * k, cy - (y - mid) * k) for x, y in raw]


def path(points):
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in points) + " Z"


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def keyframes(name, total, stops):
    """A CSS @keyframes rule from (seconds, declarations) pairs."""
    return f"@keyframes {name}{{" + "".join(f"{100 * t / total:.2f}%{{{css}}}" for t, css in stops) + "}"


def svg(width, height, alt, style, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{alt}">\n'
            f"<title>{alt}</title>\n<style>\n"
            f".t{{fill:{INK};font:500 17px {FONT}}}.s{{fill:{INK};fill-opacity:.6;font:400 15px {FONT}}}\n"
            f".l{{fill:none;stroke:{INK};stroke-opacity:.3}}.f{{fill:none;stroke:{INK};stroke-opacity:.14}}\n"
            f".h{{paint-order:stroke;stroke:{BG};stroke-width:7px;stroke-linejoin:round}}\n"
            f"{style}\n</style>\n<rect width=\"{width}\" height=\"{height}\" fill=\"{BG}\"/>\n{body}\n</svg>\n")


# ---------------------------------------------------------------------------------------------------- 1. the four steps
def usage(lang):
    T, D = TEXT[lang], 12.0                                              # one loop lasts D seconds
    cx, cy = 320, 240
    d = path(heart(cx, cy, 130, 120))
    css, body = [], []
    anim = lambda name: f"animation:{name} {D:g}s linear infinite"
    hidden = "opacity:0"

    # the target: a thin dashed outline, hidden once the liquid exists (Hide Target)
    css += [keyframes("tg", D, [(0, hidden), (0.4, "opacity:.75"), (3.0, "opacity:.75"), (3.5, hidden), (D, hidden)]), f".tg{{{anim('tg')}}}"]
    body.append(f'<path class="tg" d="{d}" fill="none" stroke="{INK}" stroke-width="1.5" stroke-dasharray="5 6"/>')

    # the droplets fly in and gather
    drops = []
    for i in range(16):
        a = 2 * math.pi * (i * 0.618 + 0.11)
        r = 210 + 70 * ((i * 37) % 10) / 10
        x, y, t0 = r * math.cos(a), 0.7 * r * math.sin(a), 3.0 + 0.5 * ((i * 53) % 10) / 10
        css += [keyframes(f"d{i}", D, [(0, f"opacity:0;transform:translate({x:.0f}px,{y:.0f}px)"), (t0, f"opacity:0;transform:translate({x:.0f}px,{y:.0f}px)"),
                                       (t0 + 0.15, f"opacity:1;transform:translate({x:.0f}px,{y:.0f}px)"), (t0 + 1.0, "opacity:1;transform:translate(0,0)"),
                                       (t0 + 1.1, "opacity:0;transform:translate(0,0)"), (D, "opacity:0;transform:translate(0,0)")]),
                f".d{i}{{{anim(f'd{i}')};animation-timing-function:ease-in}}"]
        drops.append(f'<circle class="d{i}" cx="{cx}" cy="{cy}" r="{4 + i % 3}" fill="#8d8d92"/>')
    body.append("\n".join(drops))

    # the blob grows, then empties into the shape
    css += [keyframes("bl", D, [(0, "transform:scale(0)"), (3.6, "transform:scale(0)"), (4.4, "transform:scale(1)"), (6.6, "transform:scale(0)"), (D, "transform:scale(0)")]),
            keyframes("lit", D, [(0, "stroke:#8d8d92"), (7.0, "stroke:#8d8d92"), (7.6, "stroke:#e4e4ea"), (D, "stroke:#e4e4ea")]),
            f".bl{{transform-box:fill-box;transform-origin:center;{anim('bl')}}}"]
    body.append(f'<circle class="bl" cx="{cx}" cy="{cy}" r="36" fill="#8d8d92" stroke="none"/>')

    # the metal pours along the outline; grey until the studio lights it
    css += [keyframes("pr", D, [(0, "stroke-dashoffset:100;opacity:0"), (4.35, "stroke-dashoffset:100;opacity:0"), (4.4, "stroke-dashoffset:100;opacity:1"),
                                (6.6, "stroke-dashoffset:0;opacity:1"), (11.6, "stroke-dashoffset:0;opacity:1"), (D, "stroke-dashoffset:0;opacity:0")]),
            f".pr{{stroke-dasharray:100;{anim('pr')},lit {D:g}s linear infinite}}"]
    body.append(f'<path class="pr" d="{d}" pathLength="100" fill="none" stroke="#8d8d92" stroke-width="15" stroke-linejoin="round" stroke-linecap="round"/>')

    # the studio: two coloured side panels, a top light, then the highlight that runs along the chrome
    css += [keyframes("st", D, [(0, hidden), (7.0, hidden), (7.5, "opacity:1"), (11.6, "opacity:1"), (D, hidden)]), f".st{{{anim('st')}}}",
            keyframes("gl", D, [(0, "stroke-dashoffset:100;opacity:0"), (7.6, "stroke-dashoffset:100;opacity:0"), (7.7, "stroke-dashoffset:100;opacity:1"),
                                (9.8, "stroke-dashoffset:0;opacity:1"), (10.0, "stroke-dashoffset:0;opacity:0"), (D, "stroke-dashoffset:0;opacity:0")]),
            f".gl{{stroke-dasharray:9 91;{anim('gl')}}}"]
    body.append(f'<g class="st"><rect x="56" y="120" width="8" height="240" fill="#6f86ff"/><rect x="576" y="120" width="8" height="240" fill="#a878ff"/>'
                f'<rect x="220" y="56" width="200" height="6" fill="{INK}"/>'
                f'<path d="{d}" fill="none" stroke="#ffffff" stroke-width="3" stroke-linejoin="round"/></g>')
    body.append(f'<path class="gl" d="{d}" pathLength="100" fill="none" stroke="#ffffff" stroke-width="8" stroke-linecap="round"/>')

    # the viewport, and the camera frame of the render
    css += [keyframes("rd", D, [(0, hidden), (10.0, hidden), (10.3, "opacity:1"), (11.6, "opacity:1"), (D, hidden)]), f".rd{{{anim('rd')}}}"]
    body.append('<rect class="f" x="40" y="40" width="560" height="400"/>')
    corners = "".join(f'<path d="M{x},{y + sy * 26} V{y} H{x + sx * 26}"/>' for x, y, sx, sy in ((40, 40, 1, 1), (600, 40, -1, 1), (40, 440, 1, -1), (600, 440, -1, -1)))
    body.append(f'<g class="rd" fill="none" stroke="{INK}" stroke-width="2">{corners}</g>')

    # the panel of the add-on, with the buttons in the order they are used, and the render engine below
    flash = lambda k, t: [keyframes(f"fl{k}", D, [(0, hidden), (t - 0.05, hidden), (t, "opacity:.3"), (t + 0.5, hidden), (D, hidden)]), f".fl{k}{{{anim(f'fl{k}')}}}"]
    css += flash(1, 3.0) + flash(2, 7.0) + flash(3, 10.0)
    css += [keyframes("pk", D, [(0, hidden), (1.15, hidden), (1.25, "opacity:1"), (11.6, "opacity:1"), (D, hidden)]), f".pk{{{anim('pk')}}}"]
    body.append('<rect class="f" x="640" y="40" width="280" height="238"/>'
                '<text class="s" x="660" y="76">Liquid Metal Morph</text>'
                '<text class="s" x="660" y="125">Target</text><rect class="l" x="740" y="104" width="160" height="32"/>'
                f'<text class="t pk" x="752" y="126">{T["shape"]}</text>'
                f'<rect class="fl1" x="660" y="160" width="240" height="40" fill="{INK}"/><rect class="l" x="660" y="160" width="240" height="40"/>'
                '<text class="t" x="780" y="186" text-anchor="middle">Create Liquid Metal</text>'
                f'<rect class="fl2" x="660" y="214" width="240" height="40" fill="{INK}"/><rect class="l" x="660" y="214" width="240" height="40"/>'
                '<text class="t" x="780" y="240" text-anchor="middle">Add Studio</text>'
                f'<rect class="fl3" x="640" y="300" width="280" height="40" fill="{INK}"/><rect class="f" x="640" y="300" width="280" height="40"/>'
                '<text class="s" x="660" y="325">Render Engine</text><text class="t" x="900" y="326" text-anchor="end">Cycles</text>')

    # the pointer goes from one control to the next
    at = lambda x, y, o=1: f"opacity:{o};transform:translate({x}px,{y}px)"
    css += [keyframes("pt", D, [(0, at(700, 400, 0)), (0.4, at(700, 400)), (1.0, at(878, 122)), (2.0, at(878, 122)), (2.8, at(878, 190)), (5.8, at(878, 190)),
                                (6.8, at(878, 244)), (9.0, at(878, 244)), (9.8, at(800, 322)), (11.4, at(800, 322)), (11.6, at(800, 322, 0)), (D, at(700, 400, 0))]),
            f".pt{{{anim('pt')};animation-timing-function:ease-in-out}}"]
    body.append(f'<g class="pt"><circle r="10" fill="none" stroke="{INK}" stroke-width="2"/><circle r="2.5" fill="{INK}"/></g>')

    # the four steps, the current one bright
    for k, (label, a, b) in enumerate(zip(T["steps"], (0.0, 3.0, 7.0, 10.0), (3.0, 7.0, 10.0, 11.6))):
        css += [keyframes(f"s{k}", D, [(0, "opacity:.34"), (max(a - 0.01, 0), "opacity:.34"), (a + 0.2, "opacity:1"), (b - 0.2, "opacity:1"), (b, "opacity:.34"), (D, "opacity:.34")]),
                f".s{k}{{{anim(f's{k}')}}}"]
        x = 40 + 230 * k
        body.append(f'<g class="s{k}"><text class="t" x="{x}" y="496">{k + 1}</text><text class="t" x="{x + 22}" y="496">{label}</text></g>')
    css.append("@media (prefers-reduced-motion:reduce){*{animation-play-state:paused!important;animation-delay:-9.9s!important}}")
    return svg(960, 530, T["usage_alt"], "\n".join(css), "\n".join(body))


# ---------------------------------------------------------------------------------------------------- 2. the control empty
def control_state(points, centre, empty, near, far):
    """Where each point of the shape is for a given place of the empty: (x, y, weight), weight 0 in place and 1 in the blob."""
    out = []
    for x, y in points:
        w = smooth((math.hypot(x - empty[0], y - empty[1]) - near) / (far - near))
        k = 1 - w * (1 - SQUEEZE)                                        # folded towards the centre while in the blob
        out.append((centre[0] + (x - centre[0]) * k, centre[1] + (y - centre[1]) * k, w))
    return out


def control(lang):
    T, D, step = TEXT[lang], 10.0, 0.25
    centre, start, unit = (540, 270), (100, 100), 120 / SHAPE_RADIUS
    near, far = NEAR * unit, FAR * unit
    pts = heart(*centre, 120, 56)

    def empty_at(t):                                                     # outside -> centre, a pause, then back out
        u = smooth((t - 0.6) / 4.4) if t < 6.4 else 1 - smooth((t - 6.4) / 2.8)
        return (start[0] + (centre[0] - start[0]) * u, start[1] + (centre[1] - start[1]) * u)

    times = [i * step for i in range(int(D / step) + 1)]
    states = [control_state(pts, centre, empty_at(t), near, far) for t in times]
    ani = lambda attr, values: f'<animate attributeName="{attr}" dur="{D:g}s" repeatCount="indefinite" values="{";".join(values)}"/>'
    body = []
    core = [f"{46 * math.sqrt(sum(p[2] for p in s) / len(s)):.1f}" for s in states]      # the core of the blob holds what has not left yet
    body.append(f'<circle cx="{centre[0]}" cy="{centre[1]}" r="{core[0]}" fill="{INK}" fill-opacity=".9">{ani("r", core)}</circle>')
    for i in range(len(pts)):
        col = [s[i] for s in states]
        body.append(f'<circle cx="{col[0][0]:.0f}" cy="{col[0][1]:.0f}" r="3" fill="{INK}">'
                    + ani("cx", [f"{p[0]:.0f}" for p in col]) + ani("cy", [f"{p[1]:.0f}" for p in col])
                    + ani("r", [f"{7 - 4 * p[2]:.1f}" for p in col]) + ani("fill-opacity", [f"{1 - 0.5 * p[2]:.2f}" for p in col]) + "</circle>")
    a = math.radians(-35)                                                # the labels sit on the upper right of the two circles
    lab = lambda r, name: f'<text class="s h" x="{(r + 8) * math.cos(a):.0f}" y="{(r + 8) * math.sin(a):.0f}">{name}</text>'
    moves = ";".join(f"{x:.0f},{y:.0f}" for x, y in (empty_at(t) for t in times))
    body.append(f'<g><animateTransform attributeName="transform" type="translate" dur="{D:g}s" repeatCount="indefinite" values="{moves}"/>'
                f'<circle r="{near:.0f}" fill="none" stroke="{INK}" stroke-opacity=".6" stroke-dasharray="3 6"/>'
                f'<circle r="{far:.0f}" fill="none" stroke="{INK}" stroke-opacity=".3" stroke-dasharray="3 6"/>'
                f'{lab(near, "Shape Near")}{lab(far, "Shape Far")}'
                f'<path d="M-13,0H13M0,-13V13" stroke="{INK}" stroke-width="2"/>'
                f'<text class="t h" y="-24" text-anchor="middle">{T["empty"]}</text></g>')
    for k, (name, r, o) in enumerate(zip(T["legend"], (7, 5, 3), (1, 0.75, 0.5))):
        x = 40 + 170 * k
        body.append(f'<circle cx="{x + 7}" cy="505" r="{r}" fill="{INK}" fill-opacity="{o}"/><text class="s" x="{x + 24}" y="510">{name}</text>')
    return svg(960, 540, T["control_alt"], "", "\n".join(body))


# ---------------------------------------------------------------------------------------------------- 3. the timing
def timeline(lang):
    T, D, run = TEXT[lang], 10.0, 8.0                                    # the playhead crosses in `run` seconds, then waits
    x0, x1 = 80, 880
    X = lambda tick: x0 + (x1 - x0) * tick / CLOCK
    anim = lambda name: f"animation:{name} {D:g}s linear infinite"
    css = [keyframes("ph", D, [(0, "transform:translateX(0)"), (run, f"transform:translateX({x1 - x0}px)"), (D, f"transform:translateX({x1 - x0}px)")]), f".ph{{{anim('ph')}}}"]
    body = [f'<path class="l" d="M{x0},150H{x1}"/>']
    for tick, name, anchor in ((0, "Start", "start"), (CLOCK / 4, "1/4", "middle"), (CLOCK * 5 / 6, "5/6", "middle"), (CLOCK, T["end"], "end")):
        body.append(f'<path class="l" d="M{X(tick):.0f},143V157"/><text class="s" x="{X(tick):.0f}" y="{132 if anchor == "middle" else 300}" text-anchor="{anchor}">{name}</text>')

    def window(name, a, b):                                              # bright while the playhead is between ticks a and b
        ta, tb = run * a / CLOCK, run * b / CLOCK
        stops = [(0, "opacity:.3"), (max(ta - 0.01, 0), "opacity:.3"), (ta + 0.15, "opacity:1")]
        stops += [(tb, "opacity:1"), (tb + 0.15, "opacity:.3"), (D, "opacity:.3")] if b < CLOCK else [(D - 0.3, "opacity:1"), (D, "opacity:.3")]
        return [keyframes(name, D, stops), f".{name}{{{anim(name)}}}"]

    rows = ((DROPS_IN[0], DROPS_IN[1], 186), (FRONT[0], FRONT[1], 216), (FRONT[1], CLOCK, 246))
    for k, ((a, b, y), name) in enumerate(zip(rows, T["phases"])):
        css += window(f"w{k}", a, b)
        label = (f'<text class="t" x="{X(a) - 12:.0f}" y="{y + 10}" text-anchor="end">{name}</text>' if k == 2
                 else f'<text class="t" x="{X(b) + 12:.0f}" y="{y + 10}">{name}</text>')
        body.append(f'<g class="w{k}"><rect x="{X(a):.0f}" y="{y}" width="{X(b) - X(a):.0f}" height="10" fill="{INK}"/>{label}</g>')

    # what the picture looks like at four moments, each bright during its part of the animation
    hd = path(heart(0, 0, 30, 60))
    dots = "".join(f'<circle cx="{34 * math.cos(2.4 * i):.0f}" cy="{26 * math.sin(2.4 * i + 1):.0f}" r="{2.5 + i % 2}" fill="{INK}"/>' for i in range(9))
    looks = (
        (DROPS_IN[0] - 16, DROPS_IN[0] + 26, 34, dots),
        (DROPS_IN[0] + 26, FRONT[0] + 12, 64, f'<circle r="15" fill="{INK}"/><circle cx="-27" cy="-9" r="3" fill="{INK}"/><circle cx="24" cy="15" r="3" fill="{INK}"/>'),
        (FRONT[0] + 12, FRONT[1], 131, f'<path d="{hd}" pathLength="100" fill="none" stroke="{INK}" stroke-width="5" stroke-linecap="round" stroke-dasharray="55 45"/><circle cy="-4" r="8" fill="{INK}"/>'),
        (FRONT[1], CLOCK, 222, f'<path d="{hd}" fill="none" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>'),
    )
    for k, (a, b, tick, art) in enumerate(looks):
        css += window(f"g{k}", a, b)
        body.append(f'<g class="g{k}" transform="translate({X(tick):.0f},66)">{art}</g>')
    body.append(f'<g class="ph"><path d="M{x0},112V268" stroke="{INK}" stroke-width="2"/><path d="M{x0 - 6},104H{x0 + 6}L{x0},113Z" fill="{INK}"/></g>')
    css.append("@media (prefers-reduced-motion:reduce){*{animation-play-state:paused!important;animation-delay:-4.6s!important}}")
    return svg(960, 320, T["timeline_alt"], "\n".join(css), "\n".join(body))


# ---------------------------------------------------------------------------------------------------- 4. the install
def install(lang):
    T, D = TEXT[lang], 11.0
    css, body = [], []
    anim = lambda name: f"animation:{name} {D:g}s linear infinite"
    hidden = "opacity:0"
    show = lambda name, a, b: [keyframes(name, D, [(0, hidden), (max(a - 0.01, 0), hidden), (a + 0.3, "opacity:1"), (b, "opacity:1"), (b + 0.3, hidden), (D, hidden)]),
                               f".{name}{{{anim(name)}}}"]

    # the window of Blender: a viewport with a floor line, then the sidebar with its tabs
    body.append('<rect class="l" x="400" y="40" width="520" height="330"/><path class="f" d="M400,68H920"/>'
                f'<text class="s" x="416" y="60">{T["window"]}</text>'
                '<path class="f" d="M400,300L920,250M400,250L920,300M520,68L470,370M800,68L850,370"/>')

    # the zip: it appears, then travels into the window and is swallowed
    at = lambda x, y, s=1, o=1: f"opacity:{o};transform:translate({x}px,{y}px) scale({s})"
    css += [keyframes("zp", D, [(0, at(190, 130, 1, 0)), (0.4, at(190, 130, 1, 0)), (1.0, at(190, 190)), (3.4, at(190, 190)), (5.2, at(640, 200)),
                                (5.7, at(640, 200, 0.2, 0)), (D, at(640, 200, 0.2, 0))]),
            f".zp{{{anim('zp')};animation-timing-function:ease-in-out}}"]
    body.append(f'<g class="zp"><path d="M-52,-66H28L52,-42V66H-52Z" fill="{BG}" stroke="{INK}" stroke-width="2"/><path d="M28,-66V-42H52" fill="none" stroke="{INK}" stroke-width="2"/>'
                f'<path d="M-6,-52v8m0,6v8m0,6v8m0,6v8" stroke="{INK}" stroke-width="5" stroke-dasharray="4 4"/>'
                '<text class="t" y="34" text-anchor="middle">.zip</text>'
                '<text class="s" y="96" text-anchor="middle">liquid_metal_morph.zip</text></g>')

    # the download arrow above the zip, the other way to install, the confirmation
    css += show("dl", 0.3, 1.6) + show("ot", 3.4, 6.3) + show("ok", 5.6, 7.2)
    body.append(f'<path class="dl" d="M190,52V98M172,82L190,100L208,82" fill="none" stroke="{INK}" stroke-width="2"/>')
    body.append(f'<text class="s ot" x="660" y="398" text-anchor="middle">{T["other"]}</text>')
    body.append(f'<g class="ok"><path d="M604,196l16,16l34,-36" fill="none" stroke="{INK}" stroke-width="4"/><text class="t" x="672" y="210">{T["installed"]}</text></g>')

    # the sidebar (N key) with the Liquid tab and the panel of the add-on
    css += show("sb", 7.6, 10.6) + show("key", 7.2, 8.4)
    css += [keyframes("tab", D, [(0, "opacity:0"), (8.3, "opacity:0"), (8.6, "opacity:1"), (10.6, "opacity:1"), (10.9, "opacity:0"), (D, "opacity:0")]), f".tab{{{anim('tab')}}}"]
    body.append(f'<g class="key"><rect x="622" y="170" width="56" height="56" fill="{BG}" stroke="{INK}" stroke-width="2"/><text class="t" x="650" y="206" text-anchor="middle" style="font-size:24px">N</text></g>')
    body.append(f'<g class="sb"><rect x="700" y="68" width="220" height="302" fill="{BG}"/><path class="l" d="M700,68V370M888,68V370"/>'
                '<text class="s" transform="translate(909,112) rotate(90)" style="font-size:13px">Item</text>'
                '<text class="s" transform="translate(909,170) rotate(90)" style="font-size:13px">Tool</text>'
                '<text class="s" transform="translate(909,228) rotate(90)" style="font-size:13px">View</text>'
                f'<g class="tab"><rect x="889" y="276" width="31" height="64" fill="{INK}"/><text transform="translate(909,288) rotate(90)" fill="{BG}" style="font:500 13px {FONT}">Liquid</text>'
                '<text class="s" x="716" y="100">Liquid Metal Morph</text><rect class="l" x="716" y="118" width="156" height="30"/><text class="s" x="728" y="138" style="font-size:13px">Target</text>'
                f'<rect x="716" y="162" width="156" height="34" fill="none" stroke="{INK}"/><text class="t" x="794" y="184" text-anchor="middle" style="font-size:14px">Create Liquid Metal</text>'
                '<rect class="l" x="716" y="208" width="156" height="34"/><text class="s" x="794" y="230" text-anchor="middle" style="font-size:14px">Add Studio</text></g></g>')

    for k, (label, a, b) in enumerate(zip(T["install"], (0.0, 3.4, 7.2), (3.4, 7.2, 10.6))):
        css += [keyframes(f"s{k}", D, [(0, "opacity:.34"), (max(a - 0.01, 0), "opacity:.34"), (a + 0.2, "opacity:1"), (b - 0.2, "opacity:1"), (b, "opacity:.34"), (D, "opacity:.34")]),
                f".s{k}{{{anim(f's{k}')}}}"]
        x = (40, 330, 690)[k]
        body.append(f'<g class="s{k}"><text class="t" x="{x}" y="446">{k + 1}</text><text class="t" x="{x + 22}" y="446">{label}</text></g>')
    css.append("@media (prefers-reduced-motion:reduce){*{animation-play-state:paused!important;animation-delay:-9.5s!important}}")
    return svg(960, 480, T["install_alt"], "\n".join(css), "\n".join(body))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for lang in TEXT:
        for name, make in (("usage", usage), ("control", control), ("timeline", timeline), ("install", install)):
            p = os.path.join(OUT, f"{name}-{lang}.svg")
            with open(p, "w", encoding="utf-8", newline="\n") as f:
                f.write(make(lang))
            print(f"{name}-{lang}.svg", os.path.getsize(p), "bytes")
