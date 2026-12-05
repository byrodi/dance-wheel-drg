"""Dance Wheel widget, player input and saved assignments."""
import math
import sys

from drgkit.bp import ui
from drgkit.bp.dsl import ACTOR, GS, KARR, KINPUT, KML, KSL, KSTR, KTXT, UMG, USERWIDGET, WBL, cls, t, write_spec
from drgkit.bp.hexscan import G, checked, num
from drgkit.bp.modhub import settings_kit
from drgkit.bp.ui import (BLACK_TEXT, BODY, CARBON, DARK, LABEL, LIGHT_TEXT, ORANGE, ORANGE_LIGHT, RIFT,
                          WHITE, border, box, colour, font, hbox, image, margin, oslot, shadow, slate, text, vbox,
                          vslot, w)
from drgkit.mod import current

import dance_wheel_art as art
from dance_catalog import BASE_PATHS, VICTORY_MOVES
MOD = current()
ROOT = MOD.game_path                    # /Game/_DanceWheel/
P = MOD.prefix
CORE = ROOT + P + "Mod"
KEYS = ROOT + P + "Keys"
WHEEL = ROOT + "UI/" + P + "Wheel"
ENTRY = ROOT + "UI/" + P + "Entry"
PICKER = ROOT + "UI/" + P + "Picker"

# ----------------------------------------------------------------------------- game and engine types
FSD = "/Script/FSD."
GFL = FSD + "GameFunctionLibrary"
PLAYERCHAR = FSD + "PlayerCharacter"
WINDOWWIDGET = FSD + "WindowWidget"
WINDOWMANAGER = FSD + "WindowManager"
PC = "/Script/Engine.PlayerController"
CONTROLLER = "/Script/Engine.Controller"
KEY = "/Script/InputCore.Key"
SOUND = "/Script/Engine.SoundBase"
TEXTURE = "/Script/Engine.Texture2D"
VEC2 = "/Script/CoreUObject.Vector2D"
WIDGET = UMG + "Widget:"
TEXTBLOCK = UMG + "TextBlock:"
IMAGE = UMG + "Image:"
BORDER = UMG + "Border:"

# Textures: the wheel's own shapes (Tools/dance_wheel_art.py, imported by the [[pre]] step), loaded by path at
# run time: a missing one leaves a plain rectangle, nothing breaks.
ART = ROOT + "Art/"


def tex(name):
    return "%sT_DW_%s.T_DW_%s" % (ART, name, name)


SND_HOVER = "/Game/Audio/SFX/UI/Menu/Button_RollOver_Cue.Button_RollOver_Cue"
SND_PAGE = "/Game/Audio/SFX/UI/Menu/Button_Click_Cue.Button_Click_Cue"

POSE_PATHS = tuple("/Game/CharacterStructure/Gear_Unarmed/TP/EndScreenAnims/{0}.{0}".format(name)
                   for _, name in VICTORY_MOVES)
CATEGORIES = ("ALL", "DANCES", "VICTORY MOVES")
POSE = FSD + "VictoryPose"
SKELETAL_MESH = "/Script/Engine.SkeletalMeshComponent"
ANIM = "/Script/Engine.AnimInstance"
MONTAGE = "/Script/Engine.AnimMontage"

N = 8
PAGES = 4
HOOK_EVERY = 0.5
WATCH_EVERY = 0.1
ZORDER = 30
KIT = settings_kit(MOD.name, MOD.author, MOD.full_version, ROOT, P, cls(CORE), [],
                   subtitle="Hold the wheel key to choose a dance. Tap the same key to stop.")
KIT["settings"]["variables"] += [t("Dances", "string", array=True),
                                 t("OpenKey", "struct", KEY, default="LeftAlt")]
SETTINGS_CLS = KIT["classes"]["settings"]

# ----------------------------------------------------------------------------- the wheel's look and motion
# Slate units at 1920x1080. The petal geometry lives in dance_wheel_art.py (the textures are drawn from it).
LABEL_W, LABEL_H = 150, 64
LABEL_R = 208.0          # centre to a label
NUM_R = art.A_IN + 22.0  # centre to a slot number, by the petal's inner edge
PIP = 8.0                # a page diamond: a square this wide, turned 45 degrees
PIP_STEP = 18.0          # between two diamonds
CENTRE = 95.0            # the pointer this close to the centre picks nothing
DT_MAX = 0.05            # s: the longest animation step (a hitch must not throw the petals)
HUB_OPEN = 0.07          # seconds for the centre to appear
PETALS_OPEN = 0.17       # seconds for the ring to expand from the centre
CLOSE_T = 0.16           # s of the closing fade
HOVER_SPEED = 13.0       # FInterpTo speed of a petal's highlight: the light flows from petal to petal
HOVER_SCALE = 0.07       # a highlighted petal grows by 7 % (away from the centre)
DIM = 0.25               # the other petals lose up to 25 % of their opacity while one is lit
PULSE_SPEED = 9.0        # a page change: the petals dip and the labels fade in again
# The game's overlay look: light black glass, thin orange lines, the orange bar of its panels on the outer
# edge. No plate in the centre, wide gaps: the game stays visible through the wheel.
FILL = (0.0, 0.0, 0.0, 0.5)
FILL_HOT = (ORANGE[0], ORANGE[1], ORANGE[2], 0.96)
EDGE = (ORANGE[0], ORANGE[1], ORANGE[2], 0.5)
EDGE_HOT = ORANGE_LIGHT
BAR = ORANGE
BAR_HOT = ORANGE_LIGHT
MENU_Y = art.A_OUT + 32
MENU_W, MENU_H = 100, 26


EVENT_KINDS = {"event": ("then",), "boundevent": ("then",), "customevent": ("then",),
               "inputkey": ("Pressed", "Released"), "inputaction": ("Pressed", "Released")}


def wired(graphs):
    """checked() plus: every event node starts something (an unlinked Tick once left the wheel frozen)."""
    for name, graph in checked(graphs).items():
        outs = {link[0] for link in graph["links"]}
        for node in graph["nodes"]:
            pins = EVENT_KINDS.get(node.get("k"))
            if pins and not any("%s.%s" % (node["id"], pin) in outs for pin in pins):
                raise SystemExit("%s: event %s runs nothing" % (name, node["id"]))
    return graphs


def unref(pin):
    return pin[1:] if pin.startswith("@") else pin


def txt(g, value):
    """FText of a string pin."""
    return g.rv(KTXT + ":Conv_StringToText", InString=value)


def soft(g, path, cast_to):
    """Loads an asset by path (blocking: small assets only). Returns (first node, cast node, result ref)."""
    p = g.rv(KSL + ":MakeSoftObjectPath", PathString=path)
    r = g.rv(KSL + ":Conv_SoftObjPathToSoftObjRef", SoftObjectPath=p)
    load = g.f(KSL + ":LoadAsset_Blocking", Asset=r)
    cast, out = g.cast_to(cast_to, "@%s.ReturnValue" % load)
    g.flow(load, cast)
    return load, cast, out


def ease(g, x):
    """1 - (1 - x)^3: fast out, soft landing."""
    inv = g.fsub("1", x)
    return g.fsub("1", g.fmul(inv, g.fmul(inv, inv)))


# ============================================================================= UI/DW_Wheel

def centred(node):
    node["slot"] = oslot("HAlign_Center", "VAlign_Center")
    return node


def petal_tree(i):
    """Petal i: a fill and an outline, both the top petal's shape. The box is the top petal's; the render
    transform turns it by i * 45 degrees round its pivot, which is the wheel's centre (below the box)."""
    body = w("Overlay", "PetalBody%d" % i, children=[image("Fill%d" % i, FILL, var=True, slot=oslot()),
                                                     image("Edge%d" % i, EDGE, var=True, slot=oslot()),
                                                     image("Bar%d" % i, BAR, var=True, slot=oslot())])
    petal = centred(box("Petal%d" % i, art.PETAL_W, art.PETAL_H, child=body, var=True))
    petal["props"]["RenderOpacity"] = "0.0"
    petal["props"]["RenderTransformPivot"] = "(X=%g,Y=%g)" % art.PETAL_PIVOT
    return petal


def label_tree(i):
    label = shadow(text("Label%d" % i, "", RIFT, 21, WHITE, var=True, wrap=True, justify="Center"))
    label["slot"] = {"HorizontalAlignment": "HAlign_Center", "VerticalAlignment": "VAlign_Center"}
    box_ = centred(box("LabelBox%d" % i, LABEL_W, LABEL_H, child=label, var=True))
    box_["props"]["RenderOpacity"] = "0.0"
    return box_


def num_tree(i):
    digit = text("Num%d" % i, str(i + 1), CARBON, 15, ORANGE, var=True, justify="Center")
    digit["slot"] = {"HorizontalAlignment": "HAlign_Fill", "VerticalAlignment": "VAlign_Center"}
    box_ = centred(box("NumBox%d" % i, 32, 24, child=digit, var=True))
    box_["props"]["RenderOpacity"] = "0.0"
    return box_


def centre_tree():
    """The page: "1 / 4" and four diamonds under it (the current page's orange, the others dim)."""
    page = centred(shadow(text("PageNum", "1 / %d" % PAGES, RIFT, 36, ORANGE, var=True, justify="Center"),
                          (0.0, 0.0, 0.0, 0.6)))
    page["props"]["RenderTransform"] = "(Translation=(X=0,Y=-6))"
    pips = []
    for k in range(PAGES):
        pip = centred(image("Pip%d" % k, ORANGE, size=(PIP, PIP), var=True))
        pip["props"]["RenderTransform"] = "(Translation=(X=%g,Y=30.5),Angle=45)" % ((k - (PAGES - 1) / 2.0) * PIP_STEP)
        pips.append(pip)
    for key, direction in (("Q", -1), ("E", 1)):
        label = centred(shadow(text("PageKey" + key, key, CARBON, 13, LIGHT_TEXT)))
        x = direction * ((PAGES - 1) * PIP_STEP / 2 + 19)
        label["props"]["RenderTransform"] = "(Translation=(X=%g,Y=30.5))" % x
        pips.append(label)
    return centred(box("Centre", 160, 120, child=w("Overlay", "CentreBody", children=[page] + pips), var=True))


def wheel_tree():
    icon = image("MenuMouse", ORANGE, size=(16, 20), var=True, slot=vslot(valign="VAlign_Center"))
    caption = text("MenuCaption", "MENU", CARBON, 14, LIGHT_TEXT)
    caption["slot"] = vslot(pad=(7, 0, 0, 0), valign="VAlign_Center")
    menu = border("MenuFace", FILL, child=hbox("MenuRow", [icon, caption]), var=True,
                  halign="HAlign_Center", valign="VAlign_Center")
    hint_box = centred(box("HintBox", MENU_W, MENU_H, child=menu, var=True))
    hint_box["props"]["RenderTransform"] = "(Translation=(X=0,Y=%g))" % MENU_Y
    children = ([petal_tree(i) for i in range(N)]
                + [num_tree(i) for i in range(N)]
                + [label_tree(i) for i in range(N)]
                + [centre_tree(), hint_box])
    return w("Overlay", "Root", children=children)


def wheel_members():
    variables = [
        t("Page", "int", default="0"), t("Hover", "int", default="-1"),
        t("MenuHover", "bool"), t("Pointer", "struct", VEC2), t("T", "float"), t("Dt", "float"), t("Shown", "bool"),
        t("Closing", "bool"), t("CloseAge", "float"), t("Chosen", "int", default="-1"), t("Fade", "float"),
        t("Ready", "bool"), t("HoverSnd", "object", SOUND), t("PageSnd", "object", SOUND),
        t("PagePulse", "float"), t("HMax", "float"), t("RingOpen", "float"),
    ] + [t("H%d" % i, "float") for i in range(N)]
    functions = [
        {"name": "Prepare"},
        {"name": "Open"},
        {"name": "Close", "inputs": [t("Said", "bool")]},
        {"name": "SetPage", "inputs": [t("NewPage", "int"), t("Labels", "string", array=True), t("Dir", "int")]},
        {"name": "Steer"},
    ]
    return variables, functions


def g_wheel_prepare():
    """Once, after Create: the textures (each loaded once, set on every image that uses it) and two UI sounds."""
    g = G()
    start = g.br(g.not_(g.v("Ready")))
    ready = g.put("Ready", "true")
    g.flow("entry", start, ready)
    segments = []
    for path, names in ((tex("PetalFill"), ["Fill%d" % i for i in range(N)]),
                        (tex("PetalEdge"), ["Edge%d" % i for i in range(N)]),
                        (tex("PetalBar"), ["Bar%d" % i for i in range(N)]),
                        (tex("RightMouse"), ["MenuMouse"])):
        first, cast, texture = soft(g, path, TEXTURE)
        segments.append((first, cast, [g.set_image(name, texture) for name in names]))
    for var, path in (("HoverSnd", SND_HOVER), ("PageSnd", SND_PAGE)):
        first, cast, snd = soft(g, path, SOUND)
        segments.append((first, cast, [g.put(var, snd)]))
    g.flow(ready, segments[0][0])
    for n, (first, cast, acts) in enumerate(segments):
        nxt = segments[n + 1][0] if n + 1 < len(segments) else None
        g.flow(cast, *acts)
        if nxt:
            g.flow(acts[-1], nxt)
            g.flow(cast + ".CastFailed", nxt)   # a missing asset: skip to the next one
    return g.data()


def g_wheel_open():
    g = G()
    steps = [g.put("T", "0"), g.put("Closing", "false"), g.put("Chosen", "-1"), g.put("Hover", "-1"),
             g.put("MenuHover", "false"), g.put("Pointer", g.vec("0", "0")), g.put("PagePulse", "0"), g.put("Fade", "1"), g.put("Shown", "true")]
    for i in range(N):
        steps.append(g.put("H%d" % i, "0"))
        steps.extend(g.fade("%s%d" % (name, i), "0") for name in ("Petal", "LabelBox", "NumBox"))
    steps.extend(g.fade(name, "0") for name in ("Centre", "HintBox"))
    steps.append(g.set_vis_self("HitTestInvisible"))
    g.flow("entry", *steps)
    return g.data()


def g_wheel_close():
    g = G()
    said = g.br("@entry.Said")
    keep = g.put("Chosen", g.v("Hover"))
    none = g.put("Chosen", "-1")
    rest = [g.put("Closing", "true"), g.put("CloseAge", "0")]
    g.flow("entry", said, keep, *rest)
    g.flow(said + ".else", none, rest[0])
    return g.data()


def g_wheel_set_page():
    """New page: the number and diamonds in the centre, the labels; on a turn the petals dip and the labels
    fade in."""
    g = G()
    num_text = g.rv(KSTR + ":Concat_StrStr", A=g.rv(KSTR + ":Conv_IntToString", InInt=g.k(
        "Add_IntInt", A="@entry.NewPage", B="1")), B=" / %d" % PAGES)
    steps = [g.put("Page", "@entry.NewPage"), g.set_text("PageNum", txt(g, num_text))]
    for i in range(N):
        steps.append(g.set_text("Label%d" % i, txt(g, g.at("@entry.Labels", str(i)))))
    for k in range(PAGES):
        steps.append(g.fade("Pip%d" % k, g.pick(g.ieq("@entry.NewPage", str(k)), "1", "0.3")))
    moved = g.br(g.ine("@entry.Dir", "0"))
    pulse = g.put("PagePulse", "1")
    has_snd = g.br(g.and_(g.valid(g.v("PageSnd")), g.v("Shown")))
    snd = g.f(GS + ":PlaySound2D", Sound=g.v("PageSnd"), VolumeMultiplier="0.6", PitchMultiplier="1.0",
              StartTime="0")
    g.flow("entry", *steps, moved, pulse, has_snd, snd)
    return g.data()


def g_wheel_steer():
    """The pointer: the mouse moves it anywhere on the wheel (camera input is off while open). The petal in its
    direction is picked, unless it is over the centre octagon. A new pick clicks softly."""
    g = G()
    geometry = g.rv(WIDGET + "GetCachedGeometry")
    slate = UMG + "SlateBlueprintLibrary:"
    cursor = g.f(UMG + "WidgetLayoutLibrary:GetMousePositionOnPlatform")
    local = g.rv(slate + "AbsoluteToLocal", Geometry=geometry, AbsoluteCoordinate="@" + cursor + ".ReturnValue")
    centre = g.vmul(g.rv(slate + "GetLocalSize", Geometry=geometry), "0.5")
    read_cursor = g.put("Pointer", g.vsub(local, centre))
    ptr = g.v("Pointer")
    far = g.fgt(g.vlen(ptr), num(CENTRE))
    on_menu = g.and_(g.fge(num(MENU_W / 2), g.k("Abs", A=g.vx(ptr))),
                     g.fge(num(MENU_H / 2), g.k("Abs", A=g.fsub(g.vy(ptr), num(MENU_Y)))))
    menu_hover = g.put("MenuHover", on_menu)
    face = g.k("SelectColor", A=colour(DARK), B=colour(FILL), bPickA=g.v("MenuHover"))
    menu_face = g.f(BORDER + "SetBrushColor", target=g.v("MenuFace"), InBrushColor=face)
    # 0 degrees up, clockwise
    ang = g.k("DegAtan2", Y=g.vx(ptr), X=g.fmul(g.vy(ptr), "-1"))
    sector = g.k("Percent_IntInt", A=g.k("Add_IntInt", A=g.k("Round", A=g.fdiv(ang, "45")), B=str(N)), B=str(N))
    sel = g.uid("sel")
    g.node(sel, "select", index="bool", type={"type": "int"})
    g.pins(sel, {"Index": g.and_(far, g.not_(g.v("MenuHover"))), "Option 0": "-1", "Option 1": sector})
    pick = "@%s.ReturnValue" % sel
    changed = g.br(g.ine(pick, g.v("Hover")))
    keep = g.put("Hover", pick)
    tick = g.br(g.and_(g.valid(g.v("HoverSnd")), g.ine(g.v("Hover"), "-1")))
    snd = g.f(GS + ":PlaySound2D", Sound=g.v("HoverSnd"), VolumeMultiplier="0.45", PitchMultiplier="1.1",
              StartTime="0")
    g.flow("entry", cursor, read_cursor, menu_hover, menu_face, changed, keep, tick, snd)
    return g.data()


def petal_frame(g, i, steps):
    """Each petal shares the opening radius and keeps its own hover highlight."""
    target = g.pick(g.ieq(g.v("Hover"), str(i)), "1", "0")
    h = g.put("H%d" % i, g.k("FInterpTo", Current=g.v("H%d" % i), Target=target, DeltaTime=g.v("Dt"),
                             InterpSpeed=num(HOVER_SPEED)))
    ev, hv = g.v("RingOpen"), g.v("H%d" % i)
    chosen = g.ieq(g.v("Chosen"), str(i))
    bump = g.pick(g.and_(g.v("Closing"), chosen), g.fmul(g.v("CloseAge"), "0.9"), "0")
    dip = g.fsub("1", g.fmul(g.v("PagePulse"), "0.06"))
    scale = g.fmul(g.fmul(g.fadd("0.36", g.fmul("0.64", ev)), dip),
                   g.fadd(g.fadd("1", g.fmul(num(HOVER_SCALE), hv)), bump))
    angle = i * 360.0 / N
    petal = g.place("Petal%d" % i, g.vec("0", num(art.PETAL_SHIFT)), scale, angle=num(angle))
    keep_lit = g.pick(chosen, "1", g.v("Fade"))
    dim = g.fmin("1", g.fsub("1", g.fmul(num(DIM), g.fsub(g.v("HMax"), hv))))
    alpha = g.fmul(g.fmul(ev, dim), g.pick(g.v("Closing"), g.fmul(keep_lit, g.fmax(g.v("Fade"), "0")), "1"))
    fade = g.fade("Petal%d" % i, alpha)
    fill = g.tint("Fill%d" % i, g.k("LinearColorLerp", A=colour(FILL), B=colour(FILL_HOT), Alpha=hv))
    edge = g.tint("Edge%d" % i, g.k("LinearColorLerp", A=colour(EDGE), B=colour(EDGE_HOT), Alpha=hv))
    bar = g.tint("Bar%d" % i, g.k("LinearColorLerp", A=colour(BAR), B=colour(BAR_HOT), Alpha=hv))
    r = g.fmul(num(LABEL_R), scale)
    sx, sy = math.sin(math.radians(angle)), -math.cos(math.radians(angle))
    label = g.place("LabelBox%d" % i, g.vec(g.fmul(r, num(sx)), g.fmul(r, num(sy))), scale)
    rn = g.fmul(num(NUM_R), scale)
    digit = g.place("NumBox%d" % i, g.vec(g.fmul(rn, num(sx)), g.fmul(rn, num(sy))), scale)
    digit_fade = g.fade("NumBox%d" % i, alpha)
    digit_ink = g.f(TEXTBLOCK + "SetColorAndOpacity", target=g.v("Num%d" % i), InColorAndOpacity=g.slate_of(
        g.k("LinearColorLerp", A=colour(ORANGE), B=colour(BLACK_TEXT), Alpha=hv)))
    label_fade = g.fade("LabelBox%d" % i, g.fmul(alpha, g.fsub("1", g.fmul(g.v("PagePulse"), "0.8"))))
    ink = g.k("LinearColorLerp", A=colour(WHITE), B=colour(BLACK_TEXT), Alpha=hv)
    label_ink = g.f(TEXTBLOCK + "SetColorAndOpacity", target=g.v("Label%d" % i), InColorAndOpacity=g.slate_of(ink))
    # the shadow goes with the light: dark ink on orange needs none
    shade = g.k("MakeColor", R="0", G="0", B="0", A=g.fmul("0.85", g.fsub("1", hv)))
    label_shade = g.f(TEXTBLOCK + "SetShadowColorAndOpacity", target=g.v("Label%d" % i), InShadowColorAndOpacity=shade)
    steps += [h, petal, fade, fill, edge, bar, label, label_fade, label_ink, label_shade, digit, digit_fade,
              digit_ink]


def g_wheel_events():
    """Tick (only while shown): time, pointer, petals, centre; the closing fade collapses the wheel at its end."""
    g = G()
    g.node("tick", "event", name="Tick", **{"class": USERWIDGET})
    steps = [g.put("Dt", g.fmin("@tick.InDeltaTime", num(DT_MAX))), g.put("T", g.fadd(g.v("T"), g.v("Dt")))]
    steer_br = g.br(g.not_(g.v("Closing")))
    steer = g.f("Steer")
    after_steer = g.put("PagePulse", g.k("FInterpTo", Current=g.v("PagePulse"), Target="0", DeltaTime=g.v("Dt"),
                                         InterpSpeed=num(PULSE_SPEED)))
    g.flow("tick", *steps, steer_br, steer, after_steer)
    g.flow(steer_br + ".else", after_steer)
    closing = [g.put("CloseAge", g.fadd(g.v("CloseAge"), g.v("Dt"))),
               g.put("Fade", g.fsub("1", g.fdiv(g.v("CloseAge"), num(CLOSE_T))))]
    is_closing = g.br(g.v("Closing"))
    g.flow(after_steer, is_closing, *closing)
    # the brightest petal of the last frame: the others dim against it
    top = g.v("H0")
    for i in range(1, N):
        top = g.fmax(top, g.v("H%d" % i))
    hmax = g.put("HMax", top)
    ring = g.clamp(g.fdiv(g.fsub(g.v("T"), num(HUB_OPEN)), num(PETALS_OPEN)), "0", "1")
    frame = [g.put("RingOpen", ease(g, ring))]
    for i in range(N):
        petal_frame(g, i, frame)
    g.flow(closing[-1], hmax)
    g.flow(is_closing + ".else", hmax)
    g.flow(hmax, frame[0])
    g.flow(*frame)
    centre = ease(g, g.clamp(g.fdiv(g.v("T"), num(HUB_OPEN)), "0", "1"))
    fade = g.pick(g.v("Closing"), g.fmax(g.v("Fade"), "0"), "1")
    deco = [g.fade("Centre", g.fmul(centre, fade))]
    deco.append(g.fade("HintBox", g.fmul(g.v("RingOpen"), fade)))
    hub = g.fmul(g.fadd("0.8", g.fmul("0.2", centre)), g.fadd("1", g.fmul(g.v("PagePulse"), "0.1")))
    deco.append(g.f(WIDGET + "SetRenderScale", target=g.v("Centre"), Scale=g.vec(hub, hub)))
    g.flow(frame[-1], *deco)
    done = g.br(g.and_(g.v("Closing"), g.fge(g.v("CloseAge"), num(CLOSE_T))))
    hide = [g.put("Closing", "false"), g.put("Shown", "false"), g.set_vis_self("Collapsed")]
    g.flow(deco[-1], done, *hide)
    return g.data()


def wheel_asset():
    variables, functions = wheel_members()
    graphs = {"Prepare": g_wheel_prepare(), "Open": g_wheel_open(), "Close": g_wheel_close(),
              "SetPage": g_wheel_set_page(), "Steer": g_wheel_steer(),
              "EventGraph": g_wheel_events()}
    return {"kind": "widget", "path": WHEEL, "parent": USERWIDGET, "tree": wheel_tree(),
            "variables": variables, "functions": functions, "graphs": wired(graphs),
            "class_defaults": {"Visibility": "Collapsed"}}


def core_call(g, fn, **pins):
    return g.f(cls(CORE) + ":" + fn, target=g.v("Core"), **pins)


def string(g, number):
    return g.rv(KSTR + ":Conv_IntToString", InInt=number)


def join(g, *parts):
    value = parts[0]
    for part in parts[1:]:
        value = g.rv(KSTR + ":Concat_StrStr", A=value, B=part)
    return value


def select_string(g, condition, yes, no):
    node = g.uid("select")
    g.node(node, "select", index="bool", type={"type": "string"})
    g.pins(node, {"Index": condition, "Option 0": no, "Option 1": yes})
    return "@" + node + ".ReturnValue"


def loop_range(g, first, last):
    loop = g.uid("range")
    g.node(loop, "macro", name="ForLoop")
    g.pins(loop, {"FirstIndex": first, "LastIndex": last})
    return loop, "@" + loop + ".Index"



KEY_ACTIONS = [("MouseScrollUp", "Turn", {"Dir": "-1"}), ("MouseScrollDown", "Turn", {"Dir": "1"}),
               ("Q", "Turn", {"Dir": "-1"}), ("E", "Turn", {"Dir": "1"}),
               ("LeftMouseButton", "Click", {})] + \
              [(name, "Quick", {"Slot": str(i)}) for i, name in
               enumerate(["One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight"])]


def keys_decl():
    return {"kind": "blueprint", "path": KEYS, "parent": ACTOR, "class_defaults": {"InputPriority": "100"}}


def keys_members():
    return {"kind": "members", "path": KEYS, "variables": [t("Core", "object", cls(CORE))], "functions": []}


def keys_graphs():
    g = G()
    for n, (key, fn, pins) in enumerate(KEY_ACTIONS):
        k = "key%d" % n
        g.node(k, "inputkey", key=key, consume=True)
        ok = g.br(g.valid(g.v("Core")))
        g.flow(k + ".Pressed", ok, g.f(cls(CORE) + ":" + fn, target=g.v("Core"), **pins))
    # MenuBack also uses RMB. Consume the press and complete the click before showing a window.
    core = g.v("Core")
    g.node("editClick", "inputkey", key="RightMouseButton", consume=True)
    g.flow("editClick.Pressed", g.br(g.valid(core)), g.put("EditHeld", "true", cls(CORE), core))
    g.flow("editClick.Released", g.br(g.valid(core)), g.br(g.v("EditHeld", cls(CORE), core)),
           g.f(cls(CORE) + ":Edit", target=core))
    # Catch release while the shortcut component is on top.

    g.node("release", "inputkey", key="AnyKey", consume=False)
    g.flow("release.Released", g.br(g.valid(g.v("Core"))),
           g.f(cls(CORE) + ":Release", target=g.v("Core"), ReleasedKey="@release.Key"))
    return {"kind": "graphs", "path": KEYS, "graphs": wired({"EventGraph": g.data()})}

def core_members():
    return [
        t("ModVersion", "string", default=MOD.full_version), t("InCave", "bool"),
        t("DancePawn", "object", PLAYERCHAR), t("PreviousItem", "object", FSD + "Item"),
        t("PoseStart", "int", default="-1"), t("OwnedPoses", "object", POSE, array=True),
        t("OwnedPaths", "string", array=True), t("PoseProp", "object", ACTOR),
        t("PoseMontage", "object", MONTAGE), t("PlayingPose", "bool"),
        t("ChangedCamera", "bool"), t("ActiveIndex","int", default="-1"),
        t("Wheel", "object", cls(WHEEL)), t("PickerWindow", "object", cls(PICKER)), t("Keys", "object", cls(KEYS)), t("Ctrl", "object", PC),
        t("WheelKey", "struct", KEY), t("IsOpen", "bool"), t("EditHeld", "bool"),
        t("LookBlocked", "bool"), t("HadCursor", "bool"), t("Page", "int"),
        t("CatPaths", "string", array=True), t("CatLabels", "string", array=True),
        t("DefaultOrder", "string", array=True), t("Defaults", "string", array=True), t("TIdx", "int"),
        t("TLabels", "string", array=True), t("TSlotLabel", "string"),
    ]

def core_functions():
    return [
        {"name": "FinishDance"}, {"name": "PlayVictoryPose"}, {"name": "RefreshOwned"},
        {"name": "SpawnPoseProp", "inputs": [t("Definition", "object", POSE)]},
        {"name": "DanceStateChanged", "inputs": [t("NewState","enum",FSD + "ECharacterState")]}, {"name": "BuildCatalog"}, {"name": "BuildDefaults"}, {"name": "FixSlots"},
        {"name": "Hook"}, {"name": "Watch"}, {"name": "Press", "inputs": [t("PressedKey", "struct", KEY)]},
        {"name": "Release", "inputs": [t("ReleasedKey", "struct", KEY)]}, {"name": "TryOpen"}, {"name": "OpenWheel"},
        {"name": "CloseWheel", "inputs": [t("Said", "bool")]},
        {"name": "ShowPage", "inputs": [t("Dir", "int")]},
        {"name": "Turn", "inputs": [t("Dir", "int")]},
        {"name": "Quick", "inputs": [t("Slot", "int")]},
        {"name": "Commit"}, {"name": "Click"}, {"name": "Edit"},
        {"name": "Look", "inputs": [t("Block", "bool")]},
        {"name": "Say", "inputs": [t("Path", "string")]},
        {"name": "Assign", "inputs": [t("Slot", "int"), t("Cat", "int")]},
        {"name": "ResetPage", "inputs": [t("Page", "int")]},
        {"name": "SlotLabel", "inputs": [t("Index", "int")], "outputs": [t("Label", "string")]},
        {"name": "SlotCatalog", "inputs": [t("Index", "int")], "outputs": [t("Cat", "int")]},
        {"name": "OpenPicker", "inputs": [t("NewPage", "int"), t("NewSlot", "int")]},
    ]

def setting(g, name):
    return g.v(name, SETTINGS_CLS, g.v("Settings"))


def slots(g):
    return g.v("Dances", SETTINGS_CLS, g.v("Settings"))


def make_strings(g, values):
    nid = g.uid("arr")
    g.node(nid, "makearray", n=len(values))
    g.pins(nid, {"[%d]" % i: v for i, v in enumerate(values)})
    return "@%s.Array" % nid


def g_build_catalog():
    g = G()
    load, cast, settings = soft(g, "/Game/Game/GameData/GD_DanceSettings.GD_DanceSettings", FSD + "DanceSettings")

    moves = g.v("DanceMoves", FSD + "DanceSettings", settings)
    each, item, idx = g.each(moves)
    g.node("item", "breakstruct", struct=FSD + "DanceItem")
    g.link(unref(item), "item.DanceItem")
    clip = "@item.DanceMove"
    path = g.rv(KSL + ":GetPathName", Object=clip)
    name = g.rv(KSL + ":GetObjectName", Object=clip)
    suffix = g.rv(KSTR + ":FindSubstring", SearchIn=name, Substring="Dance_")
    tail = g.rv(KSTR + ":RightChop", SourceString=name, Count=g.k("Add_IntInt", A=suffix, B="6"))
    tail = select_string(g, g.igt(suffix,"-1"), tail, name)
    caption = select_string(g, g.ieq(g.rv(KSTR + ":Len", S=tail), "1"), join(g, "Dance ", tail), tail)
    for token, label in (("SpongebobShuffle", "SpongeBob Shuffle"), ("TheWave", "The Wave"),
                         ("SchoolBoy", "School Boy"), ("DiscoDad", "Disco Dad"), ("HipMoves", "Hip Moves"),
                         ("WiggleWiggle", "Wiggle Wiggle"), ("EriksDance", "Erik's Dance")):
        caption = g.rv(KSTR + ":Replace", SourceString=caption, From=token, To=label)
    g.flow("entry", g.br(g.not_(g.has_index(g.v("Defaults"), "0"))), load)
    g.flow(cast, each + ".Exec")
    g.flow(each + ".LoopBody", g.f(KARR + ":Array_Add", TargetArray=g.v("CatPaths"),
                                    NewItem=select_string(g, g.valid(clip), path, "")),
           g.f(KARR + ":Array_Add", TargetArray=g.v("CatLabels"),
               NewItem=select_string(g, g.valid(clip), caption, "-")))
    g.flow(each + ".Completed", g.put("PoseStart", g.length(g.v("CatPaths"))),
           g.f(KARR + ":Array_Append", TargetArray=g.v("CatPaths"), SourceArray=make_strings(g, POSE_PATHS)),
           g.f(KARR + ":Array_Append", TargetArray=g.v("CatLabels"),
               SourceArray=make_strings(g, [label for label, _ in VICTORY_MOVES])), g.f("BuildDefaults"))
    return g.data()


def g_build_defaults():
    g = G()
    base = g.v("DefaultOrder")
    defaults = g.v("Defaults")
    each, path, index = g.each(base)
    exists = g.rv(KARR + ":Array_Contains", TargetArray=g.v("CatPaths"), ItemToFind=path)
    g.flow("entry", g.put("DefaultOrder", make_strings(g, BASE_PATHS)),
           g.f(KARR + ":Array_Clear", TargetArray=defaults), each + ".Exec")
    g.flow(each + ".LoopBody", g.f(KARR + ":Array_Add", TargetArray=defaults,
                                   NewItem=select_string(g, exists, path, "")))
    extra, asset, idx = g.each(g.v("CatPaths"))
    new = g.not_(g.rv(KARR + ":Array_Contains", TargetArray=base, ItemToFind=asset))
    capacity = g.igt(str(PAGES * N), g.length(defaults))
    g.flow(each + ".Completed", extra + ".Exec")
    g.flow(extra + ".LoopBody", g.br(default_candidate(g, idx, asset)), g.br(g.and_(new, capacity)), g.br(g.not_(g.rv(KSTR + ":IsEmpty", InString=asset))),
           g.f(KARR + ":Array_AddUnique", TargetArray=defaults, NewItem=asset))
    g.flow(extra + ".Completed", g.f(KARR + ":Array_Resize", TargetArray=defaults, Size=str(PAGES * N)))
    return g.data()

def g_fix_slots():
    """Keep saved assignments and fill empty or missing slots from the default pages."""
    g = G()
    ok = g.br(g.valid(g.v("Settings")))
    saved = slots(g)
    size = PAGES * N
    paths = g.v("CatPaths")
    loop, i = loop_range(g, "0", str(size - 1))
    value = g.at(saved, i)
    missing = g.not_(g.rv(KARR + ":Array_Contains", TargetArray=paths, ItemToFind=value))
    empty = g.rv(KSTR + ":IsEmpty", InString=value)
    fallback = select_string(g, g.igt(str(len(BASE_PATHS)), i), g.at(g.v("Defaults"), i), "")
    g.flow("entry", ok, g.br(g.has_index(paths, "0")), g.br(g.has_index(g.v("Defaults"), str(size - 1))),
           g.f(KARR + ":Array_Resize", TargetArray=saved, Size=str(size)), loop + ".execute")
    g.flow(loop + ".LoopBody", g.br(g.or_(empty, missing)),
           g.f(KARR + ":Array_Set", TargetArray=saved, Index=i, Item=fallback))
    extra, path, extra_index = g.each(paths)
    vacant = g.rv(KARR + ":Array_Find", TargetArray=saved, ItemToFind="")
    eligible = g.not_(g.or_(g.rv(KSTR + ":IsEmpty", InString=path),
                            g.rv(KARR + ":Array_Contains", TargetArray=g.v("DefaultOrder"), ItemToFind=path)))
    unassigned = g.not_(g.rv(KARR + ":Array_Contains", TargetArray=saved, ItemToFind=path))
    g.flow(loop + ".Completed", extra + ".Exec")
    g.flow(extra + ".LoopBody", g.br(default_candidate(g, extra_index, path)), g.br(g.and_(eligible, unassigned)), g.br(g.igt(vacant, "-1")),
           g.f(KARR + ":Array_Set", TargetArray=saved, Index=vacant, Item=path))
    return g.data()


def g_hook():
    """Bind to the controller possessing the local dwarf after travel. Reuse the key actor."""
    g = G()
    pc = g.rv(GS + ":GetPlayerController", PlayerIndex="0")
    dwarf = g.rv(GFL + ":GetLocalPlayerCharacter")
    pawn = g.rv(CONTROLLER + ":K2_GetPawn", target=pc)
    has = g.br(g.valid(pc))
    ready = g.br(g.and_(g.valid(dwarf), g.k("EqualEqual_ObjectObject", A=pawn, B=dwarf)))
    retry = g.f(KSL + ":K2_SetTimer", Object=g.me(), FunctionName="Hook", Time=num(HOOK_EVERY), bLooping="false")
    changed = g.br(g.k("NotEqual_ObjectObject", A=pc, B=g.v("Ctrl")))
    old = g.br(g.valid(g.v("Ctrl")))
    disable = g.f(ACTOR + ":DisableInput", target=g.me(), PlayerController=g.v("Ctrl"))
    opened = g.br(g.v("IsOpen"))
    close = g.f("CloseWheel", Said="false")
    widget = g.br(g.valid(g.v("Wheel")))
    remove = g.f(WIDGET + "RemoveFromParent", target=g.v("Wheel"))
    clear = g.put("Wheel")
    needs_keys = g.br(g.not_(g.valid(g.v("Keys"))))
    stop = g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName="Hook")
    keep = g.put("Ctrl", pc)
    listen = g.f(ACTOR + ":EnableInput", target=g.me(), PlayerController=g.v("Ctrl"))
    xform = g.rv(KML + ":MakeTransform")
    spawn = g.f(GS + ":BeginDeferredActorSpawnFromClass", ActorClass=cls(KEYS), SpawnTransform=xform,
                CollisionHandlingOverride="AlwaysSpawn", Owner=g.me())
    finish = g.f(GS + ":FinishSpawningActor", Actor="@%s.ReturnValue" % spawn, SpawnTransform=xform)
    cast, keys = g.cast_to(cls(KEYS), "@%s.ReturnValue" % finish)
    g.flow("entry", has, ready, stop, changed, old, opened, close, disable)
    g.after([has + ".else", ready + ".else", cast + ".CastFailed"], retry)
    g.flow(opened + ".else", disable)
    g.after([old + ".else", disable], widget)
    g.flow(widget, remove, clear)
    g.after([clear, widget + ".else"], keep)
    g.flow(keep, listen, needs_keys)
    g.flow(changed + ".else", needs_keys)
    g.flow(needs_keys, spawn, finish, cast, g.put("Keys", keys),
           g.put("Core", g.me(), cls(KEYS), g.v("Keys")))
    return g.data()


def g_press():
    g = G()
    on = g.br(g.and_(g.valid(g.v("Settings")), g.not_(g.v("IsOpen"))))
    timer = g.f(KSL + ":K2_SetTimer", Object=g.me(), FunctionName="TryOpen",
                Time="0.20", bLooping="false")
    g.flow("entry", on, g.br(g.not_(g.valid(g.rv(GFL + ":GetTopWindow")))), g.put("WheelKey", "@entry.PressedKey"), timer)
    return g.data()

def g_release():
    g = G()
    same = g.rv(KINPUT + ":EqualEqual_KeyKey", A="@entry.ReleasedKey", B=g.v("WheelKey"))
    open_ = g.br(g.v("IsOpen"))
    no_window = g.br(g.not_(g.valid(g.rv(GFL + ":GetTopWindow"))))
    g.flow("entry", g.br(same), open_, g.br(g.not_(g.v("EditHeld"))), no_window, g.f("Commit"))
    # Only an unconsumed short press still has a pending hold. Duplicate release
    # events and releases after a wheel click must leave the selected dance alone.
    pending = g.rv(KSL + ":K2_IsTimerActive", Object=g.me(), FunctionName="TryOpen")
    g.flow(open_ + ".else", g.br(pending),
           g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName="TryOpen"),
           g.br(g.valid(g.v("DancePawn"))), g.br(g.not_(g.valid(g.rv(GFL + ":GetTopWindow")))), g.f("FinishDance"))
    g.flow(no_window + ".else", g.f("CloseWheel", Said="false"))
    return g.data()


def g_try_open():
    """Still held, a dwarf of our own, no game window (terminal, menu, chat) in front: open."""
    g = G()
    held = g.rv(PC + ":IsInputKeyDown", target=g.v("Ctrl"), Key=g.v("WheelKey"))
    dwarf = g.valid(g.rv(GFL + ":GetLocalPlayerCharacter"))
    no_window = g.not_(g.valid(g.rv(GFL + ":GetTopWindow")))
    ok = g.br(g.and_(g.valid(g.v("Ctrl")), g.and_(g.and_(held, dwarf), no_window)))
    g.flow("entry", ok, g.f("OpenWheel"))
    return g.data()


def g_open_wheel():
    g = G()
    has = g.br(g.valid(g.v("Wheel")))
    make = g.f(WBL + ":Create", WidgetType=cls(WHEEL), OwningPlayer=g.v("Ctrl"))
    cast, wheel = g.cast_to(cls(WHEEL), "@%s.ReturnValue" % make)
    made = [make, cast, g.put("Wheel", wheel),
            g.f(UMG + "UserWidget:AddToViewport", target=g.v("Wheel"), ZOrder=str(ZORDER)),
            g.f(cls(WHEEL) + ":Prepare", target=g.v("Wheel"))]
    ctrl = g.v("Ctrl")
    tags = g.v("Tags", ACTOR, ctrl)
    available = g.not_(g.rv(ACTOR + ":ActorHasTag", target=ctrl, Tag="DRGToolkit.ShoutWheel.Open"))
    show = [g.f(KARR + ":Array_AddUnique", TargetArray=tags, NewItem="DRGToolkit.DanceWheel.Open"), g.put("IsOpen", "true"), g.f(cls(WHEEL) + ":Open", target=g.v("Wheel")), g.f("ShowPage", Dir="0"),
            g.f("Look", Block="true"), g.f(KSL + ":K2_SetTimer", Object=g.me(), FunctionName="Watch",
                                           Time=num(WATCH_EVERY), bLooping="true")]
    keys = g.br(g.valid(g.v("Keys")))
    enable = g.f(ACTOR + ":EnableInput", target=g.v("Keys"), PlayerController=g.v("Ctrl"))
    g.flow("entry", g.br(g.valid(ctrl)), g.br(available), g.f("RefreshOwned"), has, *show, keys, enable)
    g.flow(has + ".else", *made, show[0])
    return g.data()


def g_watch():
    """While open, WATCH_EVERY: a release that never reached us (a menu or window took the input) closes the
    wheel and gives the camera back."""
    g = G()
    held = g.rv(PC + ":IsInputKeyDown", target=g.v("Ctrl"), Key=g.v("WheelKey"))
    edit_down = g.rv(PC + ":IsInputKeyDown", target=g.v("Ctrl"), Key="RightMouseButton")
    held = g.or_(g.and_(g.v("EditHeld"), edit_down), g.and_(g.not_(g.v("EditHeld")), held))
    window = g.valid(g.rv(GFL + ":GetTopWindow"))
    lost = g.br(g.and_(g.v("IsOpen"), g.or_(g.not_(g.and_(g.valid(g.v("Ctrl")), held)), window)))
    g.flow("entry", lost, g.f("CloseWheel", Said="false"))
    return g.data()


def g_close_wheel():
    g = G()
    has = g.br(g.valid(g.v("Wheel")))
    keys = g.br(g.valid(g.v("Keys")))
    g.flow("entry", g.f(KARR + ":Array_RemoveItem", TargetArray=g.v("Tags", ACTOR, g.v("Ctrl")), Item="DRGToolkit.DanceWheel.Open"), g.put("IsOpen", "false"), g.put("EditHeld","false"), g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName="Watch"),
           g.f("Look", Block="false"), has,
           g.f(cls(WHEEL) + ":Close", target=g.v("Wheel"), Said="@entry.Said"), keys,
           g.f(ACTOR + ":DisableInput", target=g.v("Keys"), PlayerController=g.v("Ctrl")))
    g.flow(has + ".else", keys)
    return g.data()


def g_look():
    """The camera stands still while the wheel is open. SetIgnoreLookInput counts, so it is called once each way."""
    g = G()
    ctrl = g.v("Ctrl")
    opening = g.br("@entry.Block")
    changed = g.br(g.and_(g.valid(g.v("Ctrl")), g.k("NotEqual_BoolBool", A="@entry.Block", B=g.v("LookBlocked"))))
    g.flow("entry", changed, g.f(CONTROLLER + ":SetIgnoreLookInput", target=g.v("Ctrl"),
                                 bNewLookInput="@entry.Block"), g.put("LookBlocked", "@entry.Block"), opening)
    cursor = "bShowMouseCursor"
    size = g.rv(UMG + "WidgetLayoutLibrary:GetViewportSize")
    centre = g.vmul(size, "0.5")
    g.flow(opening, g.put("HadCursor", g.v(cursor, PC, ctrl)),
           g.put(cursor, "true", PC, ctrl),
           g.f(WBL + ":SetInputMode_GameAndUIEx", PlayerController=ctrl, bHideCursorDuringCapture="false"),
           g.f(PC + ":SetMouseLocation", target=ctrl, X=g.k("Round", A=g.vx(centre)), Y=g.k("Round", A=g.vy(centre))))
    # A game window that opened over the wheel owns the cursor now.
    g.flow(opening + ".else", g.br(g.not_(g.valid(g.rv(GFL + ":GetTopWindow")))),
           g.put(cursor, g.v("HadCursor"), PC, ctrl), g.br(g.not_(g.v("HadCursor"))),
           g.f(WBL + ":SetInputMode_GameOnly", PlayerController=ctrl))
    return g.data()


def g_show_page():
    g = G()
    base = g.k("Multiply_IntInt", A=g.v("Page"), B=str(N))
    steps = [g.f(KARR + ":Array_Clear", TargetArray=g.v("TLabels"))]
    for i in range(N):
        look = g.f("SlotLabel", Index=g.k("Add_IntInt", A=base, B=str(i)))
        steps += [look, g.f(KARR + ":Array_Add", TargetArray=g.v("TLabels"), NewItem="@%s.Label" % look)]
    has = g.br(g.valid(g.v("Wheel")))
    g.flow("entry", *steps, has, g.f(cls(WHEEL) + ":SetPage", target=g.v("Wheel"), NewPage=g.v("Page"),
                                     Labels=g.v("TLabels"),
                                     Dir="@entry.Dir"))
    return g.data()


def g_turn():
    g = G()
    ok = g.br(g.v("IsOpen"))
    page = g.k("Percent_IntInt", A=g.k("Add_IntInt", A=g.k("Add_IntInt", A=g.v("Page"), B="@entry.Dir"),
                                        B=str(PAGES)), B=str(PAGES))
    g.flow("entry", ok, g.put("Page", page), g.f("ShowPage", Dir="@entry.Dir"))
    return g.data()


def g_quick():
    """1-8 while the wheel is open: say that slot of the page at once (the wheel shows it as picked)."""
    g = G()
    ok = g.br(g.and_(g.v("IsOpen"), g.valid(g.v("Wheel"))))
    g.flow("entry", ok, g.put("Hover", "@entry.Slot", cls(WHEEL), g.v("Wheel")), g.f("Commit"))
    return g.data()


def g_commit():
    """Play the dance under the pointer (if any) and close."""
    g = G()
    ok = g.br(g.and_(g.v("IsOpen"), g.valid(g.v("Wheel"))))
    hover = g.v("Hover", cls(WHEEL), g.v("Wheel"))
    picked = g.br(g.igt(hover, "-1"))
    slot = g.k("Add_IntInt", A=g.k("Multiply_IntInt", A=g.v("Page"), B=str(N)), B=hover)
    say = g.f("Say", Path=g.at(slots(g), slot))
    close_said = g.f("CloseWheel", Said="true")
    close_none = g.f("CloseWheel", Said="false")
    g.flow("entry", ok, picked, say, close_said)
    g.flow(picked + ".else", close_none)
    return g.data()


def g_click():
    """Left click: play the dance under the pointer and close; over the centre nothing happens."""
    g = G()
    ok = g.br(g.and_(g.v("IsOpen"), g.valid(g.v("Wheel"))))
    picked = g.br(g.igt(g.v("Hover", cls(WHEEL), g.v("Wheel")), "-1"))
    menu = g.br(g.v("MenuHover", cls(WHEEL), g.v("Wheel")))
    g.flow("entry", ok, menu, g.f("Edit"))
    g.flow(menu + ".else", picked, g.f("Commit"))
    return g.data()


def g_edit():
    """Right click: the editor, on the dance under the pointer; over the centre, on slot 1."""
    g = G()
    ok = g.br(g.and_(g.v("IsOpen"), g.valid(g.v("Wheel"))))
    hover = g.v("Hover", cls(WHEEL), g.v("Wheel"))
    slot = g.k("Max", A=hover, B="0")
    page = g.v("Page")
    g.flow("entry", ok, g.f("CloseWheel", Said="false"), g.br(g.not_(g.valid(g.rv(GFL + ":GetTopWindow")))), g.f("OpenPicker", NewPage=page, NewSlot=slot))
    return g.data()


def g_open_picker():
    """Through the game's window manager: it shows the cursor, gives the window the input and closes it on
    Escape."""
    g = G()
    wm = g.rv(GFL + ":GetWindowManager")
    has = g.br(g.valid(wm))
    win = g.f(WINDOWMANAGER + ":OpenWindowFromClass", target=wm, WindowClass=cls(PICKER), ZOrder="60",
              ShowCursor="true")
    cast, picker = g.cast_to(cls(PICKER), "@%s.ReturnValue" % win)
    saved = g.v("PickerWindow")
    reuse = g.br(g.valid(saved))
    reopen = g.f(WINDOWMANAGER + ":OpenWindow", target=wm, Window=saved, PlayAudio="true", ShowCursor="true")
    start = g.f(cls(PICKER) + ":Start", target=saved, NewCore=g.me(), NewPage="@entry.NewPage", NewSlot="@entry.NewSlot")
    g.flow("entry", has, reuse, reopen, start)
    g.flow(reuse + ".else", win, cast, g.put("PickerWindow", picker), start)
    return g.data()


def g_assign():
    g = G()
    ok = g.br(g.and_(g.has_index(slots(g), "@entry.Slot"), g.rv(KARR + ":Array_IsValidIndex", TargetArray=g.v("CatPaths"),
                                                      IndexToTest="@entry.Cat")))
    path = g.at(g.v("CatPaths"), "@entry.Cat")
    g.flow("entry", ok, g.br(g.not_(g.rv(KSTR + ":EqualEqual_StrStr", A=g.at(slots(g),"@entry.Slot"), B=path))), g.f(KARR + ":Array_Set", TargetArray=slots(g), Index="@entry.Slot", Item=path,
                            bSizeToFit="false"), g.f("SaveSettings"))
    return g.data()


def g_reset_page():
    g = G()
    ok = g.br(g.valid(g.v("Settings")))
    loop = g.uid("loop")
    g.node(loop, "macro", name="ForLoop")
    g.pins(loop, {"FirstIndex": "0", "LastIndex": str(N - 1)})
    i = g.k("Add_IntInt", A=g.k("Multiply_IntInt", A="@entry.Page", B=str(N)), B="@%s.Index" % loop)
    g.flow("entry", ok, loop + ".execute")
    g.flow(loop + ".LoopBody", g.f(KARR + ":Array_Set", TargetArray=slots(g), Index=i,
                                    Item=g.at(g.v("Defaults"), i), bSizeToFit="false"))
    g.flow(loop + ".Completed", g.f("SaveSettings"))
    return g.data()


def g_slot_catalog():
    """The catalog index of the dance in slot Index (-1: not in the catalog, or no settings)."""
    g = G()
    ok = g.br(g.and_(g.valid(g.v("Settings")), g.rv(KARR + ":Array_IsValidIndex", TargetArray=slots(g),
                                                      IndexToTest="@entry.Index")))
    path = g.at(slots(g), "@entry.Index")
    find = g.rv(KARR + ":Array_Find", TargetArray=g.v("CatPaths"), ItemToFind=path)
    nonempty = g.br(g.not_(g.rv(KSTR + ":IsEmpty", InString=path)))
    none, found = g.put("TIdx", "-1"), g.put("TIdx", find)
    g.flow("entry", none, ok, nonempty, found, "result")
    g.flow(nonempty + ".else", "result")
    g.flow(ok + ".else", "result")
    g.link(unref(g.v("TIdx")), "result.Cat")
    return g.data()



def g_slot_label():
    g = G()
    look = g.f("SlotCatalog", Index="@entry.Index")
    index = "@" + look + ".Cat"
    label = g.at(g.v("CatLabels"), g.k("Max", A=index, B="0"))
    caption = select_string(g, is_locked(g, index), join(g, label, " (LOCKED)"), label)
    g.flow("entry", look, g.put("TSlotLabel", select_string(g, g.igt(index, "-1"), caption, "-")), "result")
    g.link(unref(g.v("TSlotLabel")), "result.Label")
    return g.data()

def dance_state_listener(g, pawn, bind):
    callback = g.uid("callback")
    node = g.uid("listener")
    g.node(callback, "createdelegate", fn="DanceStateChanged")
    g.node(node, "adddelegate" if bind else "removedelegate",
           name="OnCharacterStateChanged", **{"class": PLAYERCHAR})
    g.pins(node, {"self": pawn})
    g.link(callback + ".OutputDelegate", node + ".Delegate")
    return node


def is_pose(g, index, owner=None, target=None):
    start = g.v("PoseStart", owner, target)
    return g.and_(g.igt(start, "-1"), g.not_(g.igt(start, index)))


def default_candidate(g, index, path):
    return g.or_(g.not_(is_pose(g, index)), g.rv(KSTR + ":EqualEqual_StrStr", A=path, B=POSE_PATHS[0]))


def is_locked(g, index, owner=None, target=None):
    path = g.at(g.v("CatPaths", owner, target), g.k("Max", A=index, B="0"))
    owned = g.rv(KARR + ":Array_Contains", TargetArray=g.v("OwnedPaths", owner, target), ItemToFind=path)
    return g.and_(is_pose(g, index, owner, target), g.not_(owned))


def g_refresh_owned():
    g = G()
    dwarf = g.rv(GFL + ":GetLocalPlayerCharacter")
    character = g.rv(FSD + "ActorFunctionLibrary:GetCharacterIDFromCharacter", Character=dwarf)
    owned = g.rv(FSD + "VictoryPoseFunctionLibrary:GetOwnedVictoryPoses", characterID=character)
    each, definition, _ = g.each(g.v("OwnedPoses"))
    path = g.rv(KSL + ":Conv_SoftObjectReferenceToString", SoftObjectReference=g.v("pose", POSE, definition))
    # Keep both arrays in the same order, including an empty path for Random.
    g.flow("entry", g.f(KARR + ":Array_Clear", TargetArray=g.v("OwnedPaths")),
           g.f(KARR + ":Array_Clear", TargetArray=g.v("OwnedPoses")), g.br(g.valid(dwarf)),
           g.br(g.valid(character)), g.put("OwnedPoses", owned), each + ".Exec")
    valid = g.br(g.valid(definition))
    g.flow(each + ".LoopBody", valid, g.f(KARR + ":Array_Add", TargetArray=g.v("OwnedPaths"), NewItem=path))
    g.flow(valid + ".else", g.f(KARR + ":Array_Add", TargetArray=g.v("OwnedPaths"), NewItem=""))
    return g.data()


def g_say():
    g = G()
    dwarf = g.rv(GFL + ":GetLocalPlayerCharacter")
    index = g.rv(KARR + ":Array_Find", TargetArray=g.v("CatPaths"), ItemToFind="@entry.Path")
    # Toggle only our most recent local request; the server may still report a previous move.
    same = g.and_(g.k("EqualEqual_ObjectObject", A=g.v("DancePawn"), B=dwarf), g.ieq(g.v("ActiveIndex"), index))
    toggle = g.br(same)
    g.flow("entry", g.br(g.valid(dwarf)), g.br(g.not_(g.rv(KSTR + ":IsEmpty", InString="@entry.Path"))),
           g.br(g.igt(index, "-1")), toggle, g.f("FinishDance"))
    can_start = g.and_(g.rv(PLAYERCHAR + ":IsAlive", target=dwarf),
                       g.not_(g.or_(g.rv(PLAYERCHAR + ":IsDown", target=dwarf), g.rv(PLAYERCHAR + ":IsFrozen", target=dwarf))))
    first = g.br(g.not_(g.valid(g.v("DancePawn"))))
    pose = is_pose(g, index)
    switch = g.br(g.and_(g.valid(g.v("DancePawn")), g.or_(pose, g.v("PlayingPose"))))
    check = g.br(pose)
    owned = g.rv(KARR + ":Array_Contains", TargetArray=g.v("OwnedPaths"), ItemToFind="@entry.Path")
    g.flow(toggle + ".else", g.br(can_start), check, g.f("RefreshOwned"), g.br(owned), switch)
    g.flow(check + ".else", switch)
    g.flow(switch, g.f("FinishDance"), first)
    g.flow(switch + ".else", first)
    inv = g.v("InventoryComponent", PLAYERCHAR, dwarf)
    item = g.rv(FSD + "InventoryComponent:GetEquippedItem", target=inv)
    armed = g.br(g.and_(g.v("InCave"), g.valid(inv)))
    equipped = g.br(g.valid(item))
    unarm = g.f(FSD + "InventoryBase:EquipNull", target=inv)
    g.flow(first, g.put("DancePawn", dwarf), armed, equipped, g.put("PreviousItem", item), unarm)
    view = g.br(g.rv(PLAYERCHAR + ":IsFirstPerson", target=dwarf))
    g.after([armed + ".else", equipped + ".else", unarm],view)
    camera = g.f(PLAYERCHAR + ":SetCameraMode", target=dwarf, NewCameraMode="Follow")
    g.flow(view, g.put("ChangedCamera","true"), camera)
    start = g.put("ActiveIndex",index)
    bind = dance_state_listener(g, dwarf, True)
    g.after([view + ".else", camera], bind)
    g.after([bind, first + ".else"], start)
    local = g.br(pose)
    g.flow(start, local, g.put("PlayingPose", "true"), g.f("PlayVictoryPose"))
    g.flow(local + ".else", g.f(PLAYERCHAR + ":Server_SetIsDancing", target=dwarf, isDancing="true", danceMove=index))
    return g.data()

def g_play_victory_pose():
    g = G()
    path = g.at(g.v("CatPaths"), g.v("ActiveIndex"))
    owned_index = g.rv(KARR + ":Array_Find", TargetArray=g.v("OwnedPaths"), ItemToFind=path)
    load, cast, clip = soft(g, path, "/Script/Engine.AnimSequence")
    anim = g.rv(PLAYERCHAR + ":GetTPAnimInstance", target=g.v("DancePawn"))
    ready = g.br(g.valid(anim))
    # ABP_TP_Dwarf routes Default_Using directly to the AnimGraph root.
    play = g.f(ANIM + ":PlaySlotAnimationAsDynamicMontage", target=anim, Asset=clip,
               SlotNodeName="Default_Using", BlendInTime="0.15", BlendOutTime="0.15",
               InPlayRate="1.0", LoopCount="1", BlendOutTriggerTime="-1.0", InTimeToStartMontageAt="0.0")
    started = g.br(g.valid(g.v("PoseMontage")))
    allowed = g.br(g.igt(owned_index, "-1"))
    g.flow("entry", ready, allowed, load)
    g.flow(cast, g.f("SpawnPoseProp", Definition=g.at(g.v("OwnedPoses"), owned_index)), play, g.put("PoseMontage", "@" + play + ".ReturnValue"), started,
           g.f(KSL + ":K2_SetTimer", Object=g.me(), FunctionName="FinishDance",
               Time=g.v("SequenceLength", "/Script/Engine.AnimSequenceBase", clip), bLooping="false"))
    g.after([ready + ".else", allowed + ".else", cast + ".CastFailed", started + ".else"], g.f("FinishDance"))
    return g.data()


def g_spawn_pose_prop():
    g = G()
    definition = "@entry.Definition"
    prop_class = g.v("Prop_Actor", POSE, definition)
    load = g.f(KSL + ":LoadClassAsset_Blocking", AssetClass=prop_class)
    g.node("propClass", "classcast", **{"class": ACTOR})
    g.link(load + ".ReturnValue", "propClass.Class")
    # End-screen props have the same relative mesh transform as CharacterMesh0.
    pawn = g.v("DancePawn")
    root = g.rv(ACTOR + ":K2_GetRootComponent", target=pawn)
    transform = g.rv(ACTOR + ":GetTransform", target=pawn)
    spawn = g.f(GS + ":BeginDeferredActorSpawnFromClass", ActorClass="@propClass.$cast", SpawnTransform=transform,
                CollisionHandlingOverride="AlwaysSpawn", Owner=g.v("DancePawn"))
    actor = "@" + spawn + ".ReturnValue"
    finish = g.f(GS + ":FinishSpawningActor", Actor=actor, SpawnTransform=transform)
    prop = g.v("PoseProp")
    attach = g.f(ACTOR + ":K2_AttachToComponent", target=prop, Parent=root, LocationRule="SnapToTarget",
                 RotationRule="SnapToTarget", ScaleRule="SnapToTarget", bWeldSimulatedBodies="false")
    seq = g.v("Prop_Pose", POSE, definition)
    load_seq = g.f(KSL + ":LoadAsset_Blocking", Asset=seq)
    cast, clip = g.cast_to("/Script/Engine.AnimSequence", "@" + load_seq + ".ReturnValue")
    component = g.rv(ACTOR + ":GetComponentByClass", target=prop, ComponentClass=SKELETAL_MESH)
    cast_mesh, prop_mesh = g.cast_to(SKELETAL_MESH, component)
    prop_anim = g.rv(SKELETAL_MESH + ":GetAnimInstance", target=prop_mesh)
    g.flow("entry", g.br(g.valid(root)), g.br(g.rv(KSL + ":IsValidSoftClassReference", SoftClassReference=prop_class)),
           load, "propClass", spawn, g.br(g.valid(actor)), finish,
           g.put("PoseProp", "@" + finish + ".ReturnValue"), g.br(g.valid(prop)), attach,
           g.br(g.rv(KSL + ":IsValidSoftObjectReference", SoftObjectReference=seq)), load_seq, cast, cast_mesh,
           g.br(g.valid(prop_anim)),
           g.f(ANIM + ":PlaySlotAnimationAsDynamicMontage", target=prop_anim, Asset=clip,
               SlotNodeName="DefaultSlot", BlendInTime="0.0", BlendOutTime="0.1",
               InPlayRate="1.0", LoopCount="1", BlendOutTriggerTime="-1.0", InTimeToStartMontageAt="0.0"))
    return g.data()


def g_finish_dance():
    g = G()
    pawn = g.v("DancePawn")
    active = g.br(g.valid(pawn))
    inv = g.v("InventoryComponent", PLAYERCHAR, pawn)
    restore = g.br(g.and_(g.valid(g.v("PreviousItem")),g.valid(inv)))
    free = g.br(g.not_(g.valid(g.rv(FSD + "InventoryComponent:GetEquippedItem",target=inv))))
    equip = g.f(FSD + "InventoryComponent:Equip",target=inv,Item=g.v("PreviousItem"))
    view = g.br(g.v("ChangedCamera"))
    mode = g.v("CameraMode",PLAYERCHAR,pawn)
    unbind = dance_state_listener(g, pawn, False)
    stop = g.f(PLAYERCHAR+":Server_SetIsDancing",target=pawn,isDancing="false",danceMove="0")
    pose = g.br(g.v("PlayingPose"))
    anim = g.rv(PLAYERCHAR + ":GetTPAnimInstance", target=pawn)
    has_montage = g.br(g.and_(g.valid(anim), g.valid(g.v("PoseMontage"))))
    stop_pose = g.f(ANIM + ":Montage_Stop", target=anim, InBlendOutTime="0.15", Montage=g.v("PoseMontage"))
    has_prop = g.br(g.valid(g.v("PoseProp")))
    destroy = g.f(ACTOR + ":K2_DestroyActor", target=g.v("PoseProp"))
    g.flow("entry", g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName="FinishDance"), has_prop, destroy)
    g.after([has_prop + ".else", destroy], active)
    g.flow(active, unbind, pose,
           has_montage, stop_pose)
    g.flow(pose + ".else", stop)
    g.after([stop, stop_pose, has_montage + ".else"], restore)
    g.flow(restore, free, equip)
    g.after([restore+".else",free+".else",equip],view)
    # Respect camera transitions started by the game (for example after being downed).
    current = g.br(g.k("EqualEqual_ByteByte", A=mode, B="2"))
    camera=g.f(PLAYERCHAR+":SetCameraMode",target=pawn,NewCameraMode="FirstPerson")
    g.flow(view,current,camera)
    clear=g.put("DancePawn")
    g.after([active+".else",view+".else",current+".else",camera],clear)
    g.flow(clear, g.put("PoseProp"), g.put("PoseMontage"), g.put("PlayingPose", "false"), g.put("PreviousItem"),g.put("ChangedCamera","false"),g.put("ActiveIndex","-1"))
    return g.data()

def g_dance_state():
    g = G()
    pawn = g.v("DancePawn")
    g.flow("entry", g.br(g.valid(pawn)), g.br(g.rv(PLAYERCHAR + ":IsDown", target=pawn)), g.f("FinishDance"))
    return g.data()


def core_events():
    """BeginPlay: settings, catalog, Mod Hub, then the controller (Hook, until it exists).
    EndPlay: restore camera input and dispose of the input actor and widgets."""
    g = G()
    g.node("begin", "event", name="ReceiveBeginPlay", **{"class": ACTOR})
    gi = g.rv(GFL + ":GetFSDGameInstance")
    owner = FSD + "FSDGameInstance"
    event = "OnLocalPlayerCharacterSet"
    g.node("pawnChanged", "customevent", name="DancePawnChanged", signature=owner + ":" + event)
    def pawn_listener(name, kind):
        g.node(name, kind, name=event, **{"class":owner})
        g.pins(name, {"self":gi})
        g.link("pawnChanged.OutputDelegate", name + ".Delegate")
        return name
    bind = pawn_listener("subscribePawn", "adddelegate")
    unbind = pawn_listener("unsubscribePawn", "removedelegate")
    changed = g.k("NotEqual_ObjectObject", A=g.v("DancePawn"), B="@pawnChanged.PlayerCharacter")
    g.flow("pawnChanged", g.f("Hook"), g.br(g.igt(g.v("ActiveIndex"), "-1")), g.br(g.or_(changed,g.not_(g.valid(g.v("DancePawn"))))), g.f("FinishDance"))
    has_gi = g.br(g.valid(gi))
    g.flow("begin", has_gi, bind)
    load = g.f("LoadSettings")
    g.after([has_gi + ".else",bind],load)
    g.flow(load, g.f("BuildCatalog"),
           g.f("FixSlots"),
           g.f("SpawnHub"), g.f("Hook"))


    g.node("hotkey", "inputkey", key="AnyKey", consume=False)
    same = g.rv(KINPUT + ":EqualEqual_KeyKey", A="@hotkey.Key", B=setting(g, "OpenKey"))
    g.flow("hotkey.Pressed", g.br(g.valid(g.v("Settings"))), g.br(same), g.f("Press", PressedKey="@hotkey.Key"))
    g.flow("hotkey.Released", g.f("Release", ReleasedKey="@hotkey.Key"))
    g.node("end", "event", name="ReceiveEndPlay", **{"class": ACTOR})
    keys, picker, wheel = (g.v(name) for name in ("Keys", "PickerWindow", "Wheel"))
    has_keys = g.br(g.valid(keys))
    destroy_keys = g.f(ACTOR + ":K2_DestroyActor", target=keys)
    has_picker = g.br(g.valid(picker))
    wm = g.rv(GFL + ":GetWindowManager")
    has_manager = g.br(g.valid(wm))
    open_picker = g.br(g.rv(WINDOWMANAGER + ":IsWindowOpen", target=wm, Window=picker))
    close_picker = g.f(WINDOWWIDGET + ":CloseThisWindow", target=picker)
    clear_picker = g.put("PickerWindow")
    has_wheel = g.br(g.valid(wheel))
    has_ctrl = g.br(g.valid(g.v("Ctrl")))
    release_tag = g.f(KARR + ":Array_RemoveItem", TargetArray=g.v("Tags", ACTOR, g.v("Ctrl")), Item="DRGToolkit.DanceWheel.Open")
    has_instance = g.br(g.valid(gi))
    g.flow("end", has_instance, unbind)
    g.after([has_instance + ".else", unbind], has_ctrl)
    g.flow(has_ctrl, release_tag)
    teardown = g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName="TryOpen")
    g.after([has_ctrl + ".else", release_tag], teardown)
    g.flow(teardown, g.f("FinishDance"), g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName="Hook"),

           g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName="Watch"), g.f("Look", Block="false"),
           has_keys, destroy_keys)
    g.after([destroy_keys, has_keys + ".else"], has_picker)
    g.flow(has_picker, g.put("Core", None, cls(PICKER), picker), has_manager, open_picker, close_picker)
    g.after([has_picker + ".else", has_manager + ".else", open_picker + ".else", close_picker], clear_picker)
    g.flow(clear_picker, has_wheel, g.f(WIDGET + "RemoveFromParent", target=wheel))
    return g.data()


def core_decl():
    """DW_Mod with its members; its graphs come after the other assets have their members (phased)."""
    return {"kind": "blueprint", "path": CORE, "parent": ACTOR,
            "variables": core_members() + KIT["core_variables"],
            "functions": KIT["core_functions"] + core_functions()}



CARD_BG = (0, 0, 0, 0.55)
DANCE_COLUMNS = 6


def picker_card(name, caption, badge=False):
    style = "(Normal=%s,Hovered=%s,Pressed=%s,Disabled=%s,NormalPadding=%s,PressedPadding=%s)" % (
        ui.btn_brush(ui.CLEAR), ui.btn_brush((1, 1, 1, 0.10)), ui.btn_brush((1, 0.33, 0, 0.35)),
        ui.btn_brush(ui.CLEAR), margin(), margin())
    label = text(name + "Text", caption, RIFT, 17 if badge else 18, LIGHT_TEXT, var=True)
    label["slot"] = ui.hslot(pad=(5, 0, 5, 2))
    content = [label]
    if badge:
        content.append(text("Badge", "", CARBON, 10, LIGHT_TEXT, var=True, slot=ui.hslot(pad=(0, 0, 4, 0))))
    button = w("Button", name, True, {"WidgetStyle": style, "IsFocusable": "False"}, oslot(),
               [hbox(name + "Content", content)])
    plate = w("Overlay", name + "Plate", children=[
        border(name + "Fill", CARD_BG, var=True, slot=oslot()), button,
        image(name + "Bar", ui.BTN_BAR_DIM, size=(3, 5), var=True, slot=oslot("HAlign_Left"))])
    plate["children"][-1].setdefault("props", {})["Visibility"] = "HitTestInvisible"
    scale = w("ScaleBox", name + "Scale", props={"Stretch":"ScaleToFit","StretchDirection":"DownOnly"},
              slot=oslot("HAlign_Left", "VAlign_Center"), children=[box(name+"Height",None,31,child=plate)])
    return w("Overlay", name+"Cell", children=[scale])


def card_colors(g, name, selected, owner=None, target=None, badge=False):
    def widget(suffix):
        return g.v(suffix, owner, target) if owner else g.v(suffix)
    def tint(on, off):
        return g.k("SelectColor", A=colour(on), B=colour(off), bPickA=selected)
    steps = [g.f(BORDER+"SetBrushColor",target=widget(name+"Fill"),InBrushColor=tint(ORANGE,CARD_BG)),
             g.f(IMAGE+"SetColorAndOpacity",target=widget(name+"Bar"),InColorAndOpacity=tint(ORANGE_LIGHT,ui.BTN_BAR_DIM))]
    for label in ([name+"Text", "Badge"] if badge else [name+"Text"]):
        steps.append(g.f(TEXTBLOCK+"SetColorAndOpacity",target=widget(label),
                         InColorAndOpacity=g.slate_of(tint(BLACK_TEXT,LIGHT_TEXT))))
    return steps


def choice_decl():
    return {"kind": "widget", "path": ENTRY, "parent": USERWIDGET,
            "tree": picker_card("Choose", "", badge=True)}

def choice_members():
    return {"kind": "members", "path": ENTRY,
            "variables": [t("Picker", "object", cls(PICKER)), t("Index", "int")]}

def choice_graphs():
    g = G()
    g.node("click", "boundevent", widget="Choose", name="OnClicked")
    g.flow("click", g.br(g.valid(g.v("Picker"))), g.f(cls(PICKER) + ":AssignMove",
           target=g.v("Picker"), Index=g.v("Index")))
    return {"kind": "graphs", "path": ENTRY, "graphs": wired({"EventGraph": g.data()})}

def picker_decl():
    def buttons(prefix, count, cols):
        rows = []
        for start in range(0, count, cols):
            children = []
            for i in range(start, min(start + cols, count)):
                caption = CATEGORIES[i] if prefix == "Category" else ("Page %d" % (i + 1) if prefix == "Page" else "")
                card = picker_card(prefix + str(i), caption)
                children.append(box(prefix+"Box"+str(i), None, 44, child=card, slot=ui.hslot(fill=True,pad=(3,0,3,0))))
            rows.append(hbox(prefix + "Row%d" % start, children, slot=vslot()))
        return rows
    def heading(name):
        return text(name + "Heading", name.upper(), CARBON, 14, LABEL, slot=vslot(pad=(3, 13, 0, 3)))
    title = hbox("Header", [text("Title", "DANCE WHEEL", RIFT, ui.F_WINDOW_TITLE, ORANGE, slot=ui.hslot(fill=True)),
                 ui.game_button("CloseBtn", "CLOSE", ui.F_BUTTON, width=150)], slot=vslot())
    style = "(BackgroundImageNormal=%s,BackgroundImageHovered=%s,BackgroundImageFocused=%s,Padding=%s,Font=%s,ForegroundColor=%s)" % (
        ui.brush(CARD_BG), ui.brush(DARK), ui.brush(DARK), margin(10,1,10,1), font(BODY,18), slate(LIGHT_TEXT))
    search = w("EditableTextBox", "Search", True, {"HintText":"Search moves","WidgetStyle":style,
               "Padding":margin(10,1,10,1)}, slot=vslot(fill=True))
    toolbar = hbox("Toolbar", [text("DanceHeading", "MOVES", CARBON, ui.F_LABEL, LABEL, slot=ui.hslot(fill=True)),
                   box("SearchBox",220,42,child=vbox("Field",[ui.rule("SearchRule"),search]),slot=ui.hslot())],
                   slot=vslot(pad=(3,9,7,3)))
    foot = w("Overlay","Footer",slot=vslot(pad=(0,8,0,0)),children=[
        ui.game_button("Reset","RESET PAGE",18,primary=False,width=145,slot=oslot("HAlign_Right","VAlign_Center"))])
    body = vbox("Body", [title, text("Sub","Pick a slot, then click a dance to assign it.",BODY,ui.F_SUBTITLE,LIGHT_TEXT,
                slot=vslot(pad=(0,2,0,4))), heading("Page"), *buttons("Page", PAGES, PAGES),
                heading("Slot"), *buttons("Petal", N, 4), toolbar, *buttons("Category", len(CATEGORIES), len(CATEGORIES)),
                box("Divider",None,1,child=image("Line",(0.75,0.48,0.20,0.52)),slot=vslot(pad=(3,3,3,4))),
                w("ScrollBox", "Scroll", True, slot=vslot(fill=True), children=[
                    w("UniformGridPanel", "Choices", True, {"SlotPadding": margin(3,3,3,3), "MinDesiredSlotHeight":"42"})]),foot])
    frame = box("Frame", 1120, 665, child=ui.panel("Panel", body, fill=ui.DIALOG_BG, pad=(24, 16, 24, 16)),
                slot=oslot("HAlign_Center", "VAlign_Center"))
    return {"kind": "widget", "path": PICKER, "parent": WINDOWWIDGET, "class_defaults": {"bIsFocusable": "True"},
            "tree": w("Overlay", "Root", children=[image("Dim", (0, 0, 0, .35), slot=oslot()), frame])}

def picker_members():
    return {"kind": "members", "path": PICKER,
            "variables": [t("Core", "object", cls(CORE)), t("Page", "int"), t("Petal", "int"), t("Built", "bool"), t("Category", "int"),
                          t("Buttons","object",cls(ENTRY),array=True),t("Badges","string",array=True), t("BindingCounts","int",array=True),t("VisibleCount","int"),t("SelectedDance","int",default="-1")],
            "functions": [{"name": "Start", "inputs": [t("NewCore", "object", cls(CORE)), t("NewPage", "int"), t("NewSlot", "int")]},
                          {"name": "Build"}, {"name": "Refresh"}, {"name":"Filter"}, {"name": "AssignMove","inputs":[t("Index","int")]}]}

def picker_graphs():
    start = G()
    start.flow("entry", start.put("Core", "@entry.NewCore"), start.put("Page","@entry.NewPage"),
               start.put("Petal","@entry.NewSlot"),core_call(start, "RefreshOwned"), start.f("Build"), start.f("Refresh"), start.f("Filter"), start.f(UMG + "Widget:SetKeyboardFocus", target=start.me()))
    g = G()
    each, label, index = g.each(g.v("CatLabels", cls(CORE), g.v("Core")))
    make = g.f(WBL + ":Create", WidgetType=cls(ENTRY), OwningPlayer=g.rv(UMG + "Widget:GetOwningPlayer"))
    cast, choice = g.cast_to(cls(ENTRY), "@" + make + ".ReturnValue")
    g.flow("entry", g.br(g.not_(g.v("Built"))),g.put("Built","true"), each + ".Exec")
    g.flow(each + ".LoopBody", g.br(g.not_(g.rv(KSTR + ":IsEmpty", InString=g.at(
             g.v("CatPaths", cls(CORE), g.v("Core")),index)))),make,cast,
           g.put("Picker",g.me(),cls(ENTRY),choice),g.put("Index",index,cls(ENTRY),choice),
           g.f(KARR+":Array_Add",TargetArray=g.v("Buttons"),NewItem=choice),
           g.f(TEXTBLOCK+"SetText",target=g.v("ChooseText",cls(ENTRY),choice),InText=txt(g,label)),
           g.f(UMG + "UniformGridPanel:AddChildToUniformGrid",target=g.v("Choices"),Content=choice,
               InRow=g.k("Divide_IntInt",A=index,B=str(DANCE_COLUMNS)), InColumn=g.k("Percent_IntInt",A=index,B=str(DANCE_COLUMNS))))
    refresh = G()
    chain = ["entry"]
    for prefix,count in (("Page",PAGES),("Petal",N)):
        for i in range(count):
            if prefix == "Petal":
                ix=refresh.k("Add_IntInt",A=refresh.k("Multiply_IntInt",A=refresh.v("Page"),B=str(N)),B=str(i))
                read=core_call(refresh,"SlotLabel",Index=ix)
                chain += [read,refresh.set_text("Petal%dText"%i,txt(refresh,join(refresh,str(i+1)+"  ","@"+read+".Label")))]
            chain.extend(card_colors(refresh,prefix+str(i),refresh.ieq(refresh.v(prefix),str(i))))
    chosen = core_call(refresh,"SlotCatalog",Index=refresh.k("Add_IntInt",A=refresh.k("Multiply_IntInt",
                       A=refresh.v("Page"),B=str(N)),B=refresh.v("Petal")))
    chain.extend([chosen,refresh.put("SelectedDance","@"+chosen+".Cat")])
    badges = refresh.v("Badges")
    paths = refresh.v("CatPaths", cls(CORE), refresh.v("Core"))
    labels = refresh.v("CatLabels", cls(CORE), refresh.v("Core"))
    bindings, pos = loop_range(refresh, "0", str(N * PAGES - 1))
    read = core_call(refresh, "SlotCatalog", Index=pos)
    cat = "@" + read + ".Cat"
    page_num = string(refresh, refresh.k("Add_IntInt", A=refresh.k("Divide_IntInt", A=pos, B=str(N)), B="1"))
    slot_num = string(refresh, refresh.k("Add_IntInt", A=refresh.k("Percent_IntInt", A=pos, B=str(N)), B="1"))
    counts = refresh.v("BindingCounts")
    count = refresh.at(counts, cat)
    badge = join(refresh, "  P", page_num, ".", slot_num)
    refresh.flow(*chain, refresh.f(KARR+":Array_Clear", TargetArray=badges),
                 refresh.f(KARR+":Array_Resize",TargetArray=badges,Size=refresh.length(paths)),refresh.f(KARR+":Array_Clear",TargetArray=counts),
                 refresh.f(KARR+":Array_Resize",TargetArray=counts,Size=refresh.length(paths)),bindings+".execute")
    refresh.flow(bindings+".LoopBody",read,refresh.br(refresh.igt(cat,"-1")),
                 refresh.f(KARR+":Array_Set",TargetArray=counts,Index=cat,Item=refresh.k("Add_IntInt",A=count,B="1")),
                 refresh.br(refresh.ieq(count,"1")),refresh.f(KARR+":Array_Set",TargetArray=badges,Index=cat,Item=badge))
    each_button, button, _ = refresh.each(refresh.v("Buttons"))
    index = refresh.v("Index",cls(ENTRY),button)
    refresh.flow(bindings+".Completed", each_button+".Exec")
    refresh.flow(each_button+".LoopBody",refresh.f(TEXTBLOCK+"SetText",target=refresh.v("Badge",cls(ENTRY),button),
                 InText=txt(refresh,join(refresh,select_string(refresh, is_locked(refresh, index, cls(CORE), refresh.v("Core")), "LOCKED ", ""), refresh.at(badges,index),select_string(refresh,refresh.igt(refresh.at(counts,index),"1"),
                            join(refresh," +",string(refresh,refresh.k("Subtract_IntInt",A=refresh.at(counts,index),B="1"))),"")))),
                 *card_colors(refresh,"Choose",refresh.ieq(index,refresh.v("SelectedDance")),cls(ENTRY),button,badge=True))

    filt = G()
    rows, card, _ = filt.each(filt.v("Buttons"))
    value = filt.rv(UMG+"EditableTextBox:GetText",target=filt.v("Search"))
    query = filt.rv(KTXT+":Conv_TextToString",InText=value)
    label = filt.at(filt.v("CatLabels",cls(CORE),filt.v("Core")),filt.v("Index",cls(ENTRY),card))
    search_match = filt.or_(filt.rv(KSTR+":IsEmpty",InString=query),
                          filt.rv(KSTR+":Contains",SearchIn=label,Substring=query,bUseCase="false"))
    victory = is_pose(filt, filt.v("Index", cls(ENTRY), card), cls(CORE), filt.v("Core"))
    kind = filt.k("SelectInt", A="2", B="1", bPickA=victory)
    category = filt.v("Category")
    matches = filt.br(filt.and_(search_match, filt.or_(filt.ieq(category, "0"), filt.ieq(category, kind))))
    grid_slot = filt.rv(UMG+"WidgetLayoutLibrary:SlotAsUniformGridSlot",Widget=card)
    pos = filt.v("VisibleCount")
    tabs = []
    for i in range(len(CATEGORIES)):
        tabs.extend(card_colors(filt, "Category%d" % i, filt.ieq(category, str(i))))
    filt.flow("entry", *tabs, filt.put("VisibleCount", "0"), rows+".Exec")
    filt.flow(rows+".LoopBody",matches,filt.f(WIDGET+"SetVisibility",target=card,InVisibility="Visible"),
              filt.f(UMG+"UniformGridSlot:SetRow",target=grid_slot,InRow=filt.k("Divide_IntInt",A=pos,B=str(DANCE_COLUMNS))),
              filt.f(UMG+"UniformGridSlot:SetColumn",target=grid_slot,InColumn=filt.k("Percent_IntInt",A=pos,B=str(DANCE_COLUMNS))),
              filt.put("VisibleCount",filt.k("Add_IntInt",A=pos,B="1")))
    filt.flow(matches+".else",filt.f(WIDGET+"SetVisibility",target=card,InVisibility="Collapsed"))
    filt.flow(rows+".Completed",filt.f(UMG+"ScrollBox:ScrollToStart",target=filt.v("Scroll")))
    assign=G()
    slot=assign.k("Add_IntInt",A=assign.k("Multiply_IntInt",A=assign.v("Page"),B=str(N)),B=assign.v("Petal"))
    assign.flow("entry",assign.br(assign.ine(assign.v("SelectedDance"),"@entry.Index")),core_call(assign,"Assign",Slot=slot,Cat="@entry.Index"),assign.f("Refresh"))
    ev=G()
    for prefix,count in (("Page",PAGES),("Petal",N)):
        for i in range(count):
            name=prefix+str(i)
            ev.node(name,"boundevent",widget=name,name="OnClicked")
            ev.flow(name,ev.put(prefix,str(i)),ev.f("Refresh"))
    for i in range(len(CATEGORIES)):
        name = "Category%d" % i
        ev.node(name, "boundevent", widget=name, name="OnClicked")
        ev.flow(name, ev.br(ev.ine(ev.v("Category"), str(i))), ev.put("Category", str(i)), ev.f("Filter"))
    ev.node("query","boundevent",widget="Search",name="OnTextChanged")
    ev.flow("query",ev.br(ev.valid(ev.v("Core"))),ev.f("Filter"))
    ev.node("reset","boundevent",widget="Reset",name="OnClicked")
    ev.flow("reset",core_call(ev,"ResetPage",Page=ev.v("Page")),ev.f("Refresh"))
    ev.node("close","boundevent",widget="CloseBtn",name="OnClicked")
    ev.flow("close",ev.f(WINDOWWIDGET+":CloseThisWindow"))
    return {"kind":"graphs","path":PICKER,"graphs":wired({"EventGraph":ev.data(),"Start":start.data(),
            "Build":g.data(),"Refresh":refresh.data(),"Filter":filt.data(),"AssignMove":assign.data()})}

def hub_page():
    from drgkit.bp.modhub import iface
    page=KIT["page"]
    pad = margin(12, 4, 12, 4)
    style = "(Normal=%s,Hovered=%s,Pressed=%s,Disabled=%s,NormalPadding=%s,PressedPadding=%s)" % (
        ui.btn_brush(DARK), ui.btn_brush((0.16, 0.08, 0.04)), ui.btn_brush(ORANGE), ui.btn_brush(DARK), pad, pad)
    selector = w("InputKeySelector", "Hotkey", True, {
        "WidgetStyle": style, "TextStyle": "(Font=%s,ColorAndOpacity=%s)" % (font(RIFT, 24), slate(LIGHT_TEXT)),
        "bAllowModifierKeys": "False", "bAllowGamepadKeys": "False", "Margin": pad,
        "KeySelectionText": "PRESS A KEY", "NoKeySpecifiedText": "NONE"})
    row = hbox("KeyRow", [
        box("KeyLabelBox", 240, child=text("KeyLabel", "OPEN WHEEL", CARBON, 16, LIGHT_TEXT), slot=ui.hslot()),
        box("KeyBox", 220, 48, child=selector, slot=ui.hslot()),
        ui.game_button("ResetBtn", "RESET TO LEFT ALT", 20, primary=False, height=48,
                       slot=ui.hslot(pad=(12, 0, 0, 0)))], slot=vslot(pad=(0, 18, 0, 0)))
    hint = text("KeyHint", "Press the key box, then the new key. Escape cancels.", BODY, 18, LIGHT_TEXT,
                wrap=True, slot=vslot(pad=(240, 10, 0, 0)))
    page["tree"]["children"][0]["children"][2:] = [row, hint]
    g=G()
    core=g.v("Mod")
    saved=g.v("Settings",cls(CORE),core)
    key=g.v("OpenKey",SETTINGS_CLS,saved)
    g.node("chord","makestruct",struct="/Script/Slate.InputChord")
    g.pins("chord",{"Key":key})
    g.flow("entry",g.br(g.valid(saved)),g.f(UMG+"InputKeySelector:SetSelectedKey",target=g.v("Hotkey"),InSelectedKey="@chord.InputChord"))
    page["graphs"]["Sync"]=g.data()
    e=G()
    core=e.v("Mod")
    saved=e.v("Settings",cls(CORE),core)
    e.node("open","event",name="HubPageOpened",**{"class":iface("IHubPageWidget")})
    e.flow("open",e.f("Sync"))
    e.node("reset","boundevent",widget="ResetBtn",name="OnClicked")
    e.flow("reset",e.br(e.valid(saved)),e.put("OpenKey","LeftAlt",SETTINGS_CLS,saved),
           e.f(cls(CORE)+":SaveSettings",target=core),e.f("Sync"))
    e.node("pick","boundevent",widget="Hotkey",name="OnKeySelected")
    e.node("chord","breakstruct",struct="/Script/Slate.InputChord")
    e.link("pick.SelectedKey","chord.InputChord")
    new="@chord.Key"
    valid=e.and_(e.rv(KINPUT+":Key_IsValid",Key=new),e.not_(e.rv(KINPUT+":Key_IsMouseButton",Key=new)))
    accept=e.br(valid)
    e.flow("pick",e.br(e.valid(saved)),accept,e.br(e.not_(e.rv(KINPUT+":EqualEqual_KeyKey",A=new,B=e.v("OpenKey",SETTINGS_CLS,saved)))),
           e.put("OpenKey",new,SETTINGS_CLS,saved),e.f(cls(CORE)+":SaveSettings",target=core))
    e.flow(accept+".else",e.f("Sync"))
    ui.press_feedback(e, "ResetBtn")
    page["graphs"]["EventGraph"]=e.data()
    return page

def assets():
    names = {"BuildCatalog":g_build_catalog,"BuildDefaults":g_build_defaults, "FixSlots":g_fix_slots,"FinishDance":g_finish_dance, "PlayVictoryPose":g_play_victory_pose, "RefreshOwned":g_refresh_owned, "SpawnPoseProp":g_spawn_pose_prop, "DanceStateChanged":g_dance_state, "Hook":g_hook,
        "Watch":g_watch,"Press":g_press,"Release":g_release,"TryOpen":g_try_open,"OpenWheel":g_open_wheel,
        "CloseWheel":g_close_wheel,"ShowPage":g_show_page,"Turn":g_turn,"Quick":g_quick,"Commit":g_commit,
        "Click":g_click,"Edit":g_edit,"Look":g_look,"Say":g_say,"Assign":g_assign,"ResetPage":g_reset_page,
        "SlotLabel":g_slot_label,"SlotCatalog":g_slot_catalog,"OpenPicker":g_open_picker,"EventGraph":core_events}
    graphs={"kind":"graphs","path":CORE,"graphs":dict(KIT["core_graphs"],**wired({n:f() for n,f in names.items()}))}
    return [KIT["settings"],wheel_asset(),keys_decl(),choice_decl(),picker_decl(),core_decl(),
            keys_members(),choice_members(),picker_members(),graphs,keys_graphs(),choice_graphs(),picker_graphs(),
            hub_page(),KIT["hub"],*({"kind":"blueprint","path":ROOT+name,"parent":cls(CORE), "class_defaults":{"InCave":str(name=="InitCave")}} for name in ("InitCave","InitSpacerig"))]

if __name__ == "__main__":
    write_spec(assets(),sys.argv[1])
