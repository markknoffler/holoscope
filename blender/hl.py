# Holoscope drone builder helpers. 1 Blender unit = 1 cm. +Y is the drone's nose, +Z is up.
import bpy, bmesh, math, json, random
from mathutils import Matrix, Vector, Euler

ROLES = {
 'carbon': (0.03, 0.03, 0.04, 1), 'alu': (0.72, 0.74, 0.8, 1), 'dark_alu': (0.18, 0.19, 0.24, 1),
 'pcb': (0.04, 0.10, 0.22, 1), 'chip': (0.02, 0.02, 0.03, 1), 'gold': (0.95, 0.72, 0.2, 1),
 'copper': (0.85, 0.42, 0.2, 1), 'glass': (0.6, 0.85, 1.0, 0.35), 'rubber': (0.02, 0.02, 0.02, 1),
 'ceramic': (0.8, 0.7, 0.5, 1), 'solder': (0.82, 0.82, 0.88, 1), 'plastic': (0.1, 0.1, 0.15, 1),
 'white': (0.92, 0.92, 0.97, 1), 'violet': (0.55, 0.12, 0.95, 1), 'led_cyan': (0.2, 1, 1, 1),
 'led_pink': (1, 0.25, 0.65, 1), 'led_red': (1, 0.1, 0.12, 1), 'led_green': (0.25, 1, 0.35, 1),
 'led_violet': (0.7, 0.3, 1, 1), 'silk': (0.95, 0.95, 1, 1),
}
_mats = {}
def mat(role):
    if role in _mats and _mats[role].name in bpy.data.materials:
        return _mats[role]
    m = bpy.data.materials.get(role) or bpy.data.materials.new(role)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    c = ROLES[role]
    b.inputs['Base Color'].default_value = c
    if role.startswith('led_'):
        try:
            b.inputs['Emission Color'].default_value = c
            b.inputs['Emission Strength'].default_value = 4.0
        except Exception:
            pass
    if role in ('alu', 'gold', 'copper', 'solder', 'dark_alu'):
        b.inputs['Metallic'].default_value = 0.9
    _mats[role] = m
    m.diffuse_color = c
    return m

ROOT = None
def root(name):
    global ROOT
    ROOT = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(ROOT)
    ROOT['label'] = name
    return ROOT

def asm(name, label, kind, desc, specs=None, parent=None, extra=None):
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    e.parent = parent or ROOT
    e['label'] = label; e['kind'] = kind; e['desc'] = desc
    e['specs'] = json.dumps(specs or {})
    for k, v in (extra or {}).items():
        e[k] = v if isinstance(v, (int, float, str)) else json.dumps(v)
    return e

class P:
    """A part: one mesh object made of many primitives, grouped by material role."""
    def __init__(self, name, parent, label=None, kind='mech', desc='', specs=None, extra=None):
        self.name, self.parent = name, parent
        self.bm = bmesh.new()
        self.roles = []
        self.meta = dict(label=label or name, kind=kind, desc=desc, specs=json.dumps(specs or {}))
        for k, v in (extra or {}).items():
            self.meta[k] = v if isinstance(v, (int, float, str)) else json.dumps(v)
    def _slot(self, role):
        if role not in self.roles:
            self.roles.append(role)
        return self.roles.index(role)
    def _tag(self, verts, role):
        i = self._slot(role)
        seen = set()
        for v in verts:
            for f in v.link_faces:
                if f.index not in seen:
                    seen.add(f.index); f.material_index = i
    def _m(self, c, rot, scale):
        M = Matrix.Translation(Vector(c))
        if rot: M = M @ Euler([math.radians(a) for a in rot], 'XYZ').to_matrix().to_4x4()
        if scale: M = M @ Matrix.Diagonal(Vector((scale[0], scale[1], scale[2], 1)))
        return M
    def box(self, c, s, role='chip', rot=None):
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=self._m(c, rot, s))
        self._tag(r['verts'], role); return self
    def cyl(self, c, r, h, role='alu', axis='z', seg=20, r2=None, rot=None):
        R = {'z': (0, 0, 0), 'x': (0, 90, 0), 'y': (-90, 0, 0)}[axis]
        M = self._m(c, None, None) @ Euler([math.radians(a) for a in R], 'XYZ').to_matrix().to_4x4()
        if rot: M = self._m(c, rot, None) @ Euler([math.radians(a) for a in R], 'XYZ').to_matrix().to_4x4()
        r_ = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r,
                                   radius2=(r if r2 is None else r2), depth=h, matrix=M)
        self._tag(r_['verts'], role); return self
    def sph(self, c, r, role='glass', seg=14, scale=None):
        M = self._m(c, None, scale)
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=max(6, seg // 2), radius=r, matrix=M)
        self._tag(res['verts'], role); return self
    def torus(self, c, R, r, role='alu', segs=28, rings=8, axis='z'):
        # lathe a circle around z
        pts = [(R + r * math.cos(2 * math.pi * i / rings), r * math.sin(2 * math.pi * i / rings)) for i in range(rings)]
        vs = []
        grid = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            ring = [self.bm.verts.new((px * math.cos(a), px * math.sin(a), pz)) for px, pz in pts]
            grid.append(ring)
        for k in range(segs):
            for i in range(rings):
                try:
                    self.bm.faces.new((grid[k][i], grid[(k + 1) % segs][i], grid[(k + 1) % segs][(i + 1) % rings], grid[k][(i + 1) % rings]))
                except ValueError:
                    pass
        allv = [v for ring in grid for v in ring]
        R_ = {'z': (0, 0, 0), 'x': (0, 90, 0), 'y': (-90, 0, 0)}[axis]
        M = self._m(c, None, None) @ Euler([math.radians(a) for a in R_], 'XYZ').to_matrix().to_4x4()
        bmesh.ops.transform(self.bm, matrix=M, verts=allv)
        self.bm.verts.index_update()
        self._tag(allv, role); return self
    def prism(self, pts, z0, z1, role='carbon'):
        """extrude a 2D polygon (list of (x,y)) from z0 to z1"""
        lo = [self.bm.verts.new((x, y, z0)) for x, y in pts]
        hi = [self.bm.verts.new((x, y, z1)) for x, y in pts]
        n = len(pts)
        try:
            self.bm.faces.new(lo[::-1]); self.bm.faces.new(hi)
        except ValueError: pass
        for i in range(n):
            try: self.bm.faces.new((lo[i], lo[(i + 1) % n], hi[(i + 1) % n], hi[i]))
            except ValueError: pass
        self.bm.verts.index_update()
        self._tag(lo + hi, role); return self
    def done(self):
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me); bm.free()
        for r in self.roles: me.materials.append(mat(r))
        o = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(o)
        o.parent = self.parent
        for k, v in self.meta.items(): o[k] = v
        return o

# ---- electronics builders (all return nothing, they create parts under `a`) ----
_cnt = {}
def uid(prefix):
    _cnt[prefix] = _cnt.get(prefix, 0) + 1
    return f"{prefix}{_cnt[prefix]}"

def board(a, name, center, w, d, t=0.16, label=None, desc='', specs=None, holes=True, role='pcb', rot=None, traces=True, seed=1, vias=40):
    p = P(name, a, label or name, 'electronic', desc, specs)
    cx, cy, cz = center
    p.box(center, (w, d, t), role, rot)
    if holes:
        for sx in (-1, 1):
            for sy in (-1, 1):
                hx, hy = sx * (w / 2 - 0.45), sy * (d / 2 - 0.45)
                p.cyl((cx + hx, cy + hy, cz + t / 2 + 0.01), 0.22, 0.03, 'gold', seg=12)
    if traces:
        rnd = random.Random(seed)
        for _ in range(int(w * d * 0.9)):
            x = cx + rnd.uniform(-w / 2 + 0.6, w / 2 - 0.6); y = cy + rnd.uniform(-d / 2 + 0.6, d / 2 - 0.6)
            ln = rnd.uniform(0.8, 3.2)
            if rnd.random() < 0.5: p.box((x, y, cz + t / 2 + 0.005), (ln, 0.06, 0.012), 'copper')
            else: p.box((x, y, cz + t / 2 + 0.005), (0.06, ln, 0.012), 'copper')
    rnd = random.Random(seed + 7)
    for _ in range(vias):
        x = cx + rnd.uniform(-w / 2 + 0.5, w / 2 - 0.5); y = cy + rnd.uniform(-d / 2 + 0.5, d / 2 - 0.5)
        p.cyl((x, y, cz + t / 2 + 0.012), 0.05, 0.02, 'gold', seg=8)
    return p.done()

def qfp(a, c, size, pins, label, desc='', specs=None, role_top='chip', kind='electronic', extra=None):
    nm = uid('U')
    p = P(f"{nm}_{label.split()[0]}", a, f"{nm} · {label}", kind, desc, specs, extra)
    x, y, z = c
    h = size * 0.14
    p.box((x, y, z + h / 2), (size, size, h), role_top)
    p.cyl((x - size * 0.32, y + size * 0.32, z + h + 0.004), size * 0.06, 0.008, 'silk', seg=10)  # pin 1 dot
    pitch = size * 0.82 / pins
    for i in range(pins):
        o = -size * 0.41 + pitch * (i + 0.5)
        for s in (-1, 1):
            p.box((x + s * (size / 2 + 0.07), y + o, z + 0.035), (0.16, pitch * 0.45, 0.025), 'solder')
            p.box((x + o, y + s * (size / 2 + 0.07), z + 0.035), (pitch * 0.45, 0.16, 0.025), 'solder')
    return p.done()

def bga(a, c, size, label, desc='', specs=None, lid=True, extra=None, kind='electronic', h=None):
    nm = uid('U')
    p = P(f"{nm}_{label.split()[0]}", a, f"{nm} · {label}", kind, desc, specs, extra)
    x, y, z = c
    h = h or size * 0.1
    p.box((x, y, z + 0.06), (size, size, 0.12), 'dark_alu' if False else 'ceramic')
    if lid:
        p.box((x, y, z + 0.12 + h / 2), (size * 0.72, size * 0.72, h), 'alu')
        p.box((x, y, z + 0.12 + h + 0.004), (size * 0.5, size * 0.5, 0.01), 'dark_alu')
    else:
        p.box((x, y, z + 0.12 + h / 2), (size * 0.8, size * 0.8, h), 'chip')
    p.cyl((x - size * 0.42, y + size * 0.42, z + 0.125), size * 0.04, 0.01, 'silk', seg=8)
    return p.done()

def soic(a, c, w, d, pins_each, label, desc='', specs=None, rot=None):
    nm = uid('U')
    p = P(f"{nm}_{label.split()[0]}", a, f"{nm} · {label}", 'electronic', desc, specs)
    x, y, z = c
    p.box((x, y, z + 0.08), (w, d, 0.16), 'chip', rot)
    pitch = d * 0.85 / pins_each
    for i in range(pins_each):
        yo = -d * 0.425 + pitch * (i + 0.5)
        for s in (-1, 1):
            p.box((x + s * (w / 2 + 0.06), y + yo, z + 0.03), (0.14, pitch * 0.45, 0.02), 'solder', rot)
    return p.done()

def transistor(a, c, label='MOSFET', rot=0.0, desc='', specs=None, sz=0.5):
    nm = uid('Q')
    p = P(f"{nm}_{label.split()[0]}", a, f"{nm} · {label}", 'electronic', desc or 'Power MOSFET, SOT-223', specs)
    x, y, z = c
    p.box((x, y, z + sz * 0.3), (sz * 0.8, sz * 0.9, sz * 0.5), 'chip', (0, 0, rot))
    p.box((x, y + sz * 0.55, z + sz * 0.12), (sz * 0.5, sz * 0.25, 0.06), 'solder', (0, 0, rot))
    for k in (-1, 0, 1):
        p.box((x + k * sz * 0.3, y - sz * 0.55, z + 0.05), (0.09, sz * 0.3, 0.05), 'solder', (0, 0, rot))
    return p.done()

def passive(a, c, kind='R', rot=0.0, val='10k', size=(0.16, 0.08, 0.05)):
    nm = uid(kind)
    role = {'R': 'chip', 'C': 'ceramic', 'L': 'dark_alu'}.get(kind, 'chip')
    p = P(nm, a, f"{nm} · {val}", 'electronic', {'R': 'Thick-film resistor 0402', 'C': 'MLCC capacitor 0402', 'L': 'Ferrite bead 0402'}.get(kind, ''), {'value': val})
    x, y, z = c
    L, W, H = size
    p.box((x, y, z + H / 2), (L * 0.7, W, H), role, (0, 0, rot))
    for s in (-1, 1):
        dx, dy = s * L * 0.42 * math.cos(math.radians(rot)), s * L * 0.42 * math.sin(math.radians(rot))
        p.box((x + dx, y + dy, z + H / 2), (L * 0.2, W * 1.02, H * 1.05), 'solder', (0, 0, rot))
    return p.done()

def elcap(a, c, r, h, val='470uF 35V', label='Electrolytic capacitor'):
    nm = uid('C')
    p = P(nm, a, f"{nm} · {val}", 'electronic', 'Aluminium electrolytic capacitor, low-ESR', {'value': val, 'diameter_mm': r * 20})
    x, y, z = c
    p.cyl((x, y, z + h / 2), r, h, 'alu', seg=24)
    p.cyl((x, y, z + h + 0.004), r * 0.88, 0.01, 'dark_alu', seg=24)
    p.box((x + r * 0.72, y, z + h / 2), (r * 0.18, r * 0.5, h * 0.9), 'plastic')
    return p.done()

def inductor(a, c, s, val='1uH'):
    nm = uid('L')
    p = P(nm, a, f"{nm} · {val}", 'electronic', 'Shielded power inductor', {'value': val})
    x, y, z = c
    p.box((x, y, z + s * 0.35), (s, s, s * 0.7), 'dark_alu')
    p.box((x, y, z + s * 0.72), (s * 0.7, s * 0.7, 0.02), 'chip')
    return p.done()

def crystal(a, c, label='XTAL 16 MHz'):
    nm = uid('Y')
    p = P(nm, a, f"{nm} · {label}", 'electronic', 'Quartz crystal oscillator, HC-49 SMD', {'freq': label})
    x, y, z = c
    p.box((x, y, z + 0.1), (0.5, 0.32, 0.2), 'solder')
    return p.done()

def led(a, c, role='led_cyan', label='LED'):
    nm = uid('D')
    p = P(nm, a, f"{nm} · {label}", 'electronic', 'Status LED 0603, emission = ' + role.replace('led_', ''), {})
    x, y, z = c
    p.box((x, y, z + 0.04), (0.16, 0.08, 0.08), role)
    return p.done()

def header(a, c, n, rows=1, pitch=0.254, label='Pin header', rot=0.0, role='plastic'):
    nm = uid('J')
    p = P(nm, a, f"{nm} · {label}", 'electronic', f"{n}x{rows} 2.54mm pin header", {'pins': n * rows})
    x, y, z = c
    p.box((x, y, z + 0.1), (pitch * n, pitch * rows, 0.2), role, (0, 0, rot))
    for i in range(n):
        for j in range(rows):
            px = (i - (n - 1) / 2) * pitch; py = (j - (rows - 1) / 2) * pitch
            ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
            p.cyl((x + px * ca - py * sa, y + px * sa + py * ca, z + 0.3), 0.05, 0.25, 'gold', seg=6)
    return p.done()

def connector(a, c, size, label, desc='', specs=None, role='alu', rot=0.0, opening=True):
    nm = uid('J')
    p = P(nm, a, f"{nm} · {label}", 'electronic', desc, specs)
    x, y, z = c
    w, d, h = size
    p.box((x, y, z + h / 2), (w, d, h), role, (0, 0, rot))
    if opening:
        ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        p.box((x - sa * d * 0.5 * -1 * 0 + sa * -d * 0.0, y, z + h / 2), (w * 0.78, d * 1.02, h * 0.55), 'chip', (0, 0, rot))
        p.box((x, y, z + h / 2), (w * 0.6, d * 1.03, h * 0.12), 'gold', (0, 0, rot))
    return p.done()

def heatsink(a, c, w, d, h, fins=8, label='Heatsink', desc='Anodised aluminium pin-fin heatsink', specs=None, role='alu'):
    nm = uid('HS')
    p = P(nm, a, f"{nm} · {label}", 'mech', desc, specs)
    x, y, z = c
    p.box((x, y, z + 0.08), (w, d, 0.16), role)
    for i in range(fins):
        fx = x + (i - (fins - 1) / 2) * (w / fins)
        p.box((fx, y, z + 0.16 + h / 2), (w / fins * 0.45, d * 0.95, h), role)
    return p.done()

def standoff(p, c, h, r=0.16, role='alu'):
    p.cyl((c[0], c[1], c[2] + h / 2), r, h, role, seg=6)
    p.cyl((c[0], c[1], c[2] + h + 0.05), r * 0.7, 0.1, 'dark_alu', seg=6)

def clear_scene():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes): bpy.data.meshes.remove(m)
    _cnt.clear(); _mats.clear()

def _lathe(self, c, profile, role='alu', segs=32, axis='z', sweep=360.0, start=0.0):
    """revolve closed (r,z) profile around local z"""
    n = len(profile)
    closed = abs(sweep - 360.0) < 1e-6
    steps = segs if closed else segs + 1
    grid = []
    for k in range(steps):
        a = math.radians(start + sweep * k / segs)
        grid.append([self.bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for r, z in profile])
    last = steps if closed else steps - 1
    for k in range(last):
        k2 = (k + 1) % steps
        for i in range(n):
            try: self.bm.faces.new((grid[k][i], grid[k2][i], grid[k2][(i + 1) % n], grid[k][(i + 1) % n]))
            except ValueError: pass
    if not closed:
        for ring in (grid[0], grid[-1]):
            try: self.bm.faces.new(ring)
            except ValueError: pass
    allv = [v for g in grid for v in g]
    R_ = {'z': (0, 0, 0), 'x': (0, 90, 0), 'y': (-90, 0, 0)}[axis]
    M = self._m(c, None, None) @ Euler([math.radians(a) for a in R_], 'XYZ').to_matrix().to_4x4()
    bmesh.ops.transform(self.bm, matrix=M, verts=allv)
    self.bm.verts.index_update()
    self._tag(allv, role)
    return self
P.lathe = _lathe

def ring(p, c, r_out, r_in, h, role='alu', segs=32, axis='z'):
    p.lathe(c, [(r_in, -h / 2), (r_out, -h / 2), (r_out, h / 2), (r_in, h / 2)], role, segs, axis)

def poly_arm(p, ang_deg, r0, r1, w0, w1, z0, z1, role='carbon'):
    a = math.radians(ang_deg); ux, uy = math.cos(a), math.sin(a); vx, vy = -uy, ux
    pts = [(ux * r0 + vx * w0 / 2, uy * r0 + vy * w0 / 2), (ux * r1 + vx * w1 / 2, uy * r1 + vy * w1 / 2),
           (ux * r1 - vx * w1 / 2, uy * r1 - vy * w1 / 2), (ux * r0 - vx * w0 / 2, uy * r0 - vy * w0 / 2)]
    p.prism(pts, z0, z1, role)
