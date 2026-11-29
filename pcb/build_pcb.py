#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Thomas Mohaupt
# SPDX-License-Identifier: MIT
"""Build usb-powersupply.kicad_pcb from the schematic netlist.

Run with KiCad's bundled Python, for example:
  KICAD_CONFIG_HOME=<cfg> /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 \
      pcb/build_pcb.py <netlist.net> usb-powersupply.kicad_pcb

Board: 80 x 50 mm, origin at (100, 100). Front panel edge is y = 100 (top),
J1 edge is y = 150 (bottom). J1 sits between the two fuse rows. Channel 1 is the left half, channel 2 the right
half (same layout shifted by +40 mm). Plain rectangle, no slot.

Output variants per channel share one spot at the front edge (centre x = UX):
SMD USB-C receptacle (J103) or USB-A (J102). Only one of them gets populated.
The USB-A front face sits on the board edge.
"""
import os, re, sys
import pcbnew

NETLIST, OUT = sys.argv[1], sys.argv[2]
FPLIB = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/'
MM = pcbnew.FromMM
def V(x, y): return pcbnew.VECTOR2I(MM(x), MM(y))

DNP = {'J102', 'J202', 'JP102', 'JP202'}
DX = 40.0  # channel 2 offset

# ---------------------------------------------------------------- netlist
t = open(NETLIST).read()
comps = {}
for m in re.finditer(r'\(comp\s+\(ref "([^"]+)"\)\s+\(value "([^"]*)"\)\s+\(footprint "([^"]*)"\)(.*?)\(tstamps "([^"]+)"\)', t, re.S):
    flds = dict(re.findall(r'\(field\s+\(name "([^"]+)"\)\s+"((?:[^"\\]|\\.)*)"\)', m.group(4)))
    comps[m.group(1)] = dict(value=m.group(2), fp=m.group(3), uuid=m.group(5), fields=flds)
pinnet = {}
for m in re.finditer(r'\(net\s+\(code "?\d+"?\)\s+\(name "([^"]*)"\)(.*?)(?=\(net\s+\(code|\Z)', t, re.S):
    for r, p in re.findall(r'\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)', m.group(2)):
        pinnet[(r, p)] = m.group(1)

board = pcbnew.BOARD()

# title block: copied from the schematic so revision, date and company stay in sync
SCH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'usb-powersupply.kicad_sch')
tbs = re.search(r'\(title_block(.*?)\n\t\)', open(SCH).read(), re.S).group(1)
tb = pcbnew.TITLE_BLOCK()
def tbv(key):
    m = re.search(r'\(' + key + r' "((?:[^"\\]|\\.)*)"\)', tbs)
    return m.group(1) if m else ''
tb.SetTitle(tbv('title')); tb.SetDate(tbv('date')); tb.SetRevision(tbv('rev')); tb.SetCompany(tbv('company'))
for i, c in re.findall(r'\(comment (\d) "((?:[^"\\]|\\.)*)"\)', tbs):
    tb.SetComment(int(i) - 1, c)
board.SetTitleBlock(tb)
board.SetCopperLayerCount(2)
nets = {}
def net(name):
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        nets[name] = n
    return nets[name]
for n in sorted(set(pinnet.values())):
    net(n)

# ---------------------------------------------------------------- placement
# ref (channel 1 / shared): (x, y, rotation)
UX = 116.5   # centre of the output connector spot, channel 1
CX = 128.5   # centre of the R108/R107/C103/R109 column (pad 1 = VOUT on the left)
FX, FY = 131.5, 144.0   # fuse clip pad 1 (+5V, right end) of channel 1
P1 = {
    'J103': (UX, 102.4, 180),        # USB-C receptacle, 1 mm further out than rev G
    'J102': (UX + 3.5, 112.99, 180), # USB-A, front face (footprint y = 12.99) on the board edge
    'R108': (CX, 103.2, 0), 'R107': (CX, 105.6, 0), 'C103': (CX, 108.0, 0), 'R109': (CX, 110.4, 0),
    'C102': (110.0, 124.8, 0),
    # jumper headers right of C102, pin 1 at the bottom
    'JP101': (127.5, 123.54, 180),   # off switch (Q102 build)
    'D101': (131.5, 123.54, 180),    # LED header, pin 1 = K, pin 2 = A
    'JP102': (135.5, 123.54, 180),   # switch-only build
    'Q101': (118.0, 134.5, 90),
    'C105': (122.24, 133.2, 270), 'R103': (124.5, 135.5, 90), 'C104': (127.0, 135.5, 90),
    # driver block above the gate network (rev of 2026-11-28): R106 and Q102 in one row,
    # R104 / R105 upright below Q102, pad 2 (CTRL) of both at the top
    'R106': (128.0, 130.15, 0), 'Q102': (134.6, 130.15, 180),
    'R104': (131.75, 134.85, 90), 'R105': (135.6, 134.85, 270),
    'F103': (FX, FY, 180),           # 5x20 inline clips, pad 1 (+5V) on the right
}
# J1 centred between the fuse holders: F103 centre at FX - 10, F203 at FX - 10 + DX; 5.08 mm pin pitch
J1X = (FX - 10.0 + DX / 2) - 2.54   # pin 1 (+5V)
SHARED = {'J1': (J1X, 144.5, 0)}
HOLES = [(103.5, 103.5), (176.5, 103.5), (103.5, 146.5), (176.5, 146.5)]
TY = 147.6   # +5V trunk below the fuse rows
FUSE_FP = 'Fuse:Fuseholder_Clip-5x20mm_Littelfuse_111_Inline_P20.00x5.00mm_D1.05mm_Horizontal'

def ref2(r): return re.sub(r'^([A-Z]+)1(\d\d)$', r'\g<1>2\2', r)

place = dict(SHARED)
for r, (x, y, a) in P1.items():
    place[r] = (x, y, a)
    place[ref2(r)] = (x + DX, y, a)

fps = {}
for ref, c in comps.items():
    if re.match(r'^F\d03$', ref):
        c['fp'] = FUSE_FP
    lib, name = c['fp'].split(':')
    fp = pcbnew.FootprintLoad(FPLIB + lib + '.pretty', name)
    assert fp is not None, c['fp']
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetReference(ref)
    fp.SetValue(c['value'])
    fp.Value().SetVisible(False)
    fp.Reference().SetTextSize(V(0.8, 0.8)); fp.Reference().SetTextThickness(MM(0.12))
    if re.match(r'^(JP\d02|JP\d01|D\d01)$', ref):
        fp.Reference().SetVisible(False)
    fp.SetPath(pcbnew.KIID_PATH('/' + c['uuid']))
    fp.SetSheetname('usb-powersupply')
    fp.SetSheetfile('usb-powersupply.kicad_sch')
    x, y, a = place[ref]
    fp.SetPosition(V(x, y))
    fp.SetOrientationDegrees(a)
    for k, v in c['fields'].items():
        if k in ('Footprint', 'Datasheet') or not v:
            continue
        fp.SetField(k, v)
        fl = fp.GetField(k)
        if fl and k not in ('Reference', 'Value'):
            fl.SetVisible(False)
            fl.SetLayer(pcbnew.F_Fab)
    if ref in DNP:
        fp.SetDNP(True)
    for pad in fp.Pads():
        n = pinnet.get((ref, pad.GetNumber()))
        if n:
            pad.SetNet(net(n))
    board.Add(fp)
    fps[ref] = fp
# reference label positions (channel 1 coordinates, upright text)
REFPOS = {
    # R107 / C103 / R109 right of their parts, just past the CC1 via at CX + 2.6
    'R108': (CX, 101.5), 'R107': (CX + 4.9, 105.6), 'C102': (118.75, 124.8, 90), 'C103': (CX + 4.9, 108.0), 'R109': (CX + 4.9, 110.4),
    'C105': (122.24, 130.4), 'R103': (124.2, 138.1), 'C104': (126.5, 132.9),
    'R106': (128.0, 128.6), 'Q102': (134.6, 127.7), 'R104': (130.1, 134.85, 90), 'R105': (133.95, 134.85, 90),
    'J103': (UX, 109.3), 'F103': (FX - 10.0, 144.15, 180),   # fuse label inside the holder
}
for r, v in REFPOS.items():
    for rr, dx in ((r, 0.0), (ref2(r), DX)):
        tx = fps[rr].Reference()
        tx.SetPosition(V(v[0] + dx, v[1]))
        tx.SetTextAngleDegrees(v[2] if len(v) > 2 else 0)
fps['J1'].Reference().SetPosition(V(J1X + 2.54, 136.0))
missing = set(place) - set(comps)
assert not missing, missing

for i, (x, y) in enumerate(HOLES, 1):
    fp = pcbnew.FootprintLoad(FPLIB + 'MountingHole.pretty', 'MountingHole_3.2mm_M3')
    fp.SetFPID(pcbnew.LIB_ID('MountingHole', 'MountingHole_3.2mm_M3'))
    fp.SetReference(f'H{i}')
    fp.Reference().SetVisible(False)
    fp.SetValue('M3')
    fp.Value().SetVisible(False)
    fp.SetBoardOnly(True)
    fp.SetExcludedFromBOM(True)
    fp.SetPosition(V(x, y))
    board.Add(fp)

# ---------------------------------------------------------------- outline
def edge_line(a, b):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(V(*a)); s.SetEnd(V(*b))
    s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1))
    board.Add(s)
def edge_arc(start, mid, end):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_ARC)
    s.SetArcGeometry(V(*start), V(*mid), V(*end))
    s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1))
    board.Add(s)
pts = [(100, 100), (180, 100), (180, 150), (100, 150), (100, 100)]
for a, b in zip(pts, pts[1:]): edge_line(a, b)

# ---------------------------------------------------------------- routing helpers
def padpos(spec, ch):
    """'Q101.4' or 'F103.1#2' (second pad with that number) -> (x, y)."""
    ref, num = spec.split('.', 1)
    idx = 0
    if '#' in num:
        num, idx = num.split('#'); idx = int(idx) - 1
    if ch == 2 and ref not in SHARED:
        ref = ref2(ref)
    pads = [p for p in fps[ref].Pads() if p.GetNumber() == num]
    p = pads[idx].GetPosition()
    return (pcbnew.ToMM(p.x), pcbnew.ToMM(p.y))

def pt(p, ch):
    if isinstance(p, str):
        return padpos(p, ch)
    return (p[0] + (DX if ch == 2 else 0), p[1])

def netname(n, ch):
    if ch == 2:
        n = n.replace('VOUT1', 'VOUT2').replace('CTRL1', 'CTRL2')
        n = re.sub(r'\(([A-Z]+)1(\d\d)', r'(\g<1>2\2', n)
    return n

def track(netn, width, layer, points, ch=1):
    ps = [pt(p, ch) for p in points]
    for a, b in zip(ps, ps[1:]):
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(V(*a)); tr.SetEnd(V(*b))
        tr.SetWidth(MM(width)); tr.SetLayer(layer)
        tr.SetNet(net(netname(netn, ch)))
        board.Add(tr)

def via(netn, p, ch=1, d=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(V(*pt(p, ch)))
    v.SetWidth(MM(d)); v.SetDrill(MM(drill))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetNet(net(netname(netn, ch)))
    board.Add(v)

def zone(netn, layer, poly, ch=1, prio=1, full=True, clearance=0.3):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net(netname(netn, ch)))
    o = z.Outline(); o.NewOutline()
    for p in poly:
        x, y = pt(p, ch)
        o.Append(MM(x), MM(y))
    z.SetAssignedPriority(prio)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if full else pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetLocalClearance(MM(clearance))
    z.SetMinThickness(MM(0.25))
    board.Add(z)

F, B = pcbnew.F_Cu, pcbnew.B_Cu
VOUT, VIN, GATE = '/VOUT1', 'Net-(C104-Pad1)', 'Net-(Q101-G)'
QD, CTRL, LEDA = 'Net-(JP102-A)', '/CTRL1', 'Net-(D101-A)'
CC1, CC2 = 'Net-(J103-CC1)', 'Net-(J103-CC2)'

# ---------------------------------------------------------------- channel routing
for ch in (1, 2):
    # USB-C: GND pads to the shell, VBUS pads joined below the CC pads and run to the VOUT column
    track('GND', 0.5, F, ['J103.A12', 'J103.SH#3'], ch)
    track('GND', 0.5, F, ['J103.B12', 'J103.SH#1'], ch)
    track(VOUT, 0.7, F, ['J103.A9', (UX - 1.52, 108.0)], ch)
    track(VOUT, 0.7, F, ['J103.B9', (UX + 1.52, 108.0)], ch)
    track(VOUT, 0.7, F, [(UX - 1.52, 108.0), 'C103.1'], ch)
    track(VOUT, 0.5, F, ['R108.1', 'R109.1'], ch)
    track('GND', 0.4, F, ['C103.2', (130.9, 108.9)], ch)
    via('GND', (130.9, 108.9), ch)
    # CC lines drop to the bottom layer, run right under the VBUS track and come up next to their pull-ups
    track(CC1, 0.25, F, ['J103.A5', (UX + 0.5, 107.0)], ch)
    via(CC1, (UX + 0.5, 107.0), ch)
    track(CC1, 0.25, B, [(UX + 0.5, 107.0), (CX + 2.6, 107.0), (CX + 2.6, 105.6)], ch)
    via(CC1, (CX + 2.6, 105.6), ch)
    track(CC1, 0.25, F, [(CX + 2.6, 105.6), 'R107.2'], ch)
    track(CC2, 0.25, F, ['J103.B5', (UX - 0.5, 107.0)], ch)
    via(CC2, (UX - 0.5, 107.0), ch)
    track(CC2, 0.25, B, [(UX - 0.5, 107.0), (UX - 0.5, 108.0), (CX + 3.6, 108.0), (CX + 3.6, 103.2)], ch)
    via(CC2, (CX + 3.6, 103.2), ch)
    track(CC2, 0.25, F, [(CX + 3.6, 103.2), 'R108.2'], ch)
    # LED resistor to the LED header
    track(LEDA, 0.4, F, ['R109.2', (131.5, 112.4), 'D101.2'], ch)
    # gate network: Q101 gate along the C105 / R103 / C104 pads, then up to R106
    track(GATE, 0.4, F, ['Q101.4', (119.91, 134.5), 'C104.2', 'R106.1'], ch)
    # Q102 drain: R106 in the same row, switch header SW from above
    track(QD, 0.4, F, ['R106.2', 'Q102.3'], ch)
    track(QD, 0.4, F, ['JP102.1', (135.5, 125.0), (133.66, 126.85), 'Q102.3'], ch)
    # Q102 source to ground
    track('GND', 0.4, F, ['Q102.2', (137.0, 129.2)], ch)
    via('GND', (137.0, 129.2), ch)
    # CTRL from the off-switch header, on the bottom layer under the headers and down the inner edge
    track(CTRL, 0.3, B, ['JP101.1', (127.5, 125.5), (137.9, 125.5), (137.9, 133.8)], ch)
    via(CTRL, (137.9, 133.8), ch)
    track(CTRL, 0.3, F, [(137.9, 133.8), 'R105.1'], ch)
    track(CTRL, 0.3, F, ['Q102.1', 'R105.1', 'R104.2'], ch)
    # R105 bottom pad to ground
    track('GND', 0.4, F, ['R105.2', (135.6, 137.2)], ch)
    via('GND', (135.6, 137.2), ch)
    # +5V: fuse clip pads, divider supply straight up to R104
    track('+5V', 2.0, F, ['F103.1#1', 'F103.1#2'], ch)
    track('+5V', 2.5, F, ['F103.1#1', (FX, TY)], ch)
    track('+5V', 0.4, F, ['F103.1#1', (131.75, 142.0), 'R104.1'], ch)
    # copper zones on the top layer
    zone(VOUT, F, [(107.5, 107.8), (124.8, 107.8), (124.8, 133.0), (107.5, 133.0)], ch, prio=2, full=False)
    zone(VIN, F, [(110.0, 135.4), (128.2, 135.4), (128.2, 140.4), (123.0, 140.4), (123.0, 146.5), (110.0, 146.5)], ch, prio=2, full=False)

# shared +5V trunk from J1 to both channels
track('+5V', 2.5, F, [(FX, TY), (FX + DX, TY)])
track('+5V', 2.5, F, ['J1.1', (J1X, TY)])

# ground planes on both layers
outline = [(100.3, 100.3), (179.7, 100.3), (179.7, 149.7), (100.3, 149.7)]
zone('GND', B, outline, prio=0, full=False)
zone('GND', F, outline, prio=0, full=False)

# a few stitching vias between the two ground planes
for p in [(106.0, 128.0), (106.0, 138.0), (146.0, 128.0), (148.5, 138.0), (108.0, 148.5),
          (142.0, 131.0),
          (108.5, 106.0), (148.5, 106.0), (140.0, 108.0), (140.0, 115.5),
          (166.5, 141.6)]:   # anchors the top fill between F203 and the R204 supply track
    via('GND', p)

# ---------------------------------------------------------------- silkscreen labels
def silk(txt, x, y, size=1.0, layer=pcbnew.F_SilkS):
    tx = pcbnew.PCB_TEXT(board)
    tx.SetText(txt); tx.SetPosition(V(x, y)); tx.SetLayer(layer)
    tx.SetTextSize(V(size, size)); tx.SetTextThickness(MM(size * 0.15))
    board.Add(tx)
    return tx
# channel labels left of the USB-C receptacle, outside the USB-A outline, below H1's keep-out
silk('CH1', 107.9, 103.0, 1.5).SetTextAngleDegrees(90); silk('CH2', 147.9, 103.0, 1.5).SetTextAngleDegrees(90)
silk('+5V', J1X, 137.6); silk('GND', J1X + 5.08, 137.6)
for ch, dx in ((1, 0), (2, DX)):
    silk('OFF', 127.5 + dx, 118.8, 0.8)
    silk('LED', 131.5 + dx, 118.8, 0.8)
    silk('SW', 135.5 + dx, 118.8, 0.8)
# title block, in the middle of the board left of the C202 label: rev, then company and date as the next lines
silk('USB PSU rev ${REVISION}', 139.38, 118.43, 1.4).SetTextAngleDegrees(90)
silk('${COMPANY}', 141.6, 119.7, 1.0).SetTextAngleDegrees(90); silk('${ISSUE_DATE}', 143.51, 119.38, 1.0).SetTextAngleDegrees(90)

filler = pcbnew.ZONE_FILLER(board)
filler.Fill(board.Zones())
pcbnew.SaveBoard(OUT, board)
print('saved', OUT, len(fps), 'footprints')
