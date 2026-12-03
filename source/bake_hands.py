#!/usr/bin/env python3
"""Gloved hands for the weapons, from the MakeHuman CC0 base mesh.

The game's sculpted hands (models.js) are smooth blobs: no fingers, no knuckles, a painted-on cuff.
This replaces them with the MakeHuman base mesh's real hand and forearm, posed to grip each weapon
(the fingers curled around the weapon's grip), shaded with a real CC0 fabric scan - Poly Haven's
"Scuba Suede", a waterproof neoprene suede - sampled triplanar in the shader (see W_TEX, kind 6), so
the glove has a weave, a nap and a roughness at full sharpness with no uv seams anywhere.

Output:
  assets/hands0.bin   rifle: right hand on the stock wrist, left hand on the fore-end
  assets/hands1.bin   harpoon gun: right hand on the pistol grip
  assets/hands2.bin   arc lance: right hand on the pistol grip, left hand under the body
  assets/hands_c.jpg, hands_n.jpg, hands_o.jpg   the glove: colour, GL normal, occlusion/rough/metal

Sources (CC0, cached in source/.cache/hands):
  base.obj, default.mhskel, default_weights.mhw   makehumancommunity/makehuman
  scuba_suede_{diff,nor_gl,arm}_1k.jpg             polyhaven.com/a/scuba_suede

  python3 bake_hands.py [--weapon rifle|harpoon|lance] [--preview DIR]
"""
import json, math, os, struct, sys, urllib.request
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'assets')
CACHE = os.path.join(HERE, '.cache', 'hands')
MH = 'https://raw.githubusercontent.com/makehumancommunity/makehuman/master/makehuman/data'
PH = 'https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/scuba_suede/'
SRC = {
    'base.obj': MH + '/3dobjs/base.obj',
    'default.mhskel': MH + '/rigs/default.mhskel',
    'default_weights.mhw': MH + '/rigs/default_weights.mhw',
    'scuba_suede_diff.jpg': PH + 'scuba_suede_diff_1k.jpg',
    'scuba_suede_nor.jpg': PH + 'scuba_suede_nor_gl_1k.jpg',
    'scuba_suede_arm.jpg': PH + 'scuba_suede_arm_1k.jpg',
}

# ---------------------------------------------------------------- sources

def fetch():
    os.makedirs(CACHE, exist_ok=True)
    for name, url in SRC.items():
        f = os.path.join(CACHE, name)
        if not os.path.exists(f) or not os.path.getsize(f):
            print('get', name)
            tmp = f + '.part'
            urllib.request.urlretrieve(url, tmp)  # noqa: S310 - fixed https/cc0 urls
            os.replace(tmp, f)

def load_obj():
    V, VT, F = [], [], []
    for ln in open(os.path.join(CACHE, 'base.obj')):
        if ln.startswith('v '):
            V.append([float(x) for x in ln.split()[1:4]])
        elif ln.startswith('vt '):
            VT.append([float(x) for x in ln.split()[1:3]])
        elif ln.startswith('f '):
            F.append([[int(y) - 1 for y in x.split('/')[:2]] for x in ln.split()[1:]])
    return np.array(V), np.array(VT), np.array(F)

# ---------------------------------------------------------------- rig

def rot_axis(axis, ang):
    a = axis / (np.linalg.norm(axis) + 1e-12)
    x, y, z = a
    c, s = math.cos(ang), math.sin(ang)
    C = 1 - c
    return np.array([[c + x * x * C, x * y * C - z * s, x * z * C + y * s],
                     [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
                     [z * x * C - y * s, z * y * C + x * s, c + z * z * C]])

def rot_between(a, b):
    a = a / (np.linalg.norm(a) + 1e-12)
    b = b / (np.linalg.norm(b) + 1e-12)
    ax = np.cross(a, b)
    s = np.linalg.norm(ax)
    if s < 1e-9:
        return np.eye(3)
    return rot_axis(ax, math.atan2(s, float(a @ b)))

def norm(v):
    return v / (np.linalg.norm(v) + 1e-12)

class Rig:
    def __init__(self, V, skel):
        self.J = {k: V[v].mean(0) for k, v in skel['joints'].items()}
        self.B = skel['bones']
        self.head = {b: self.J[self.B[b]['head']] for b in self.B}
        self.tail = {b: self.J[self.B[b]['tail']] for b in self.B}
        self.order = []
        def visit(b):
            if b in self.order:
                return
            p = self.B[b]['parent']
            if p:
                visit(p)
            self.order.append(b)
        for b in self.B:
            visit(b)
        self.Rl = {b: np.eye(3) for b in self.B}
        self.GR, self.GT = {}, {}

    def solve(self):
        for b in self.order:
            p = self.B[b]['parent']
            pr = self.GR[p] if p else np.eye(3)
            pt = self.GT[p] if p else np.zeros(3)
            self.GR[b] = pr @ self.Rl[b]
            self.GT[b] = pr @ (self.head[b] - self.Rl[b] @ self.head[b]) + pt

    def world(self, b, p):
        return self.GR[b] @ p + self.GT[b]

    def joint(self, b):
        return self.GR[b] @ self.head[b] + self.GT[b]

# ---------------------------------------------------------------- pose
# curl: degrees for the three phalanx segments of the four fingers; thumb: its three segments plus
# an adduction angle. The fist closes to a tunnel ~3.5 cm across, the stock wrist and pistol grips.
RIGID = dict(curl=(40, 78, 50), thumb=(30, 55, 45), adduct=35)

def pose_hand(rig, side, curl, thumb, adduct):
    S = '.' + side
    DOWN = np.array([0.0, -1.0, 0.0])
    arm = rig.head['lowerarm01' + S] - rig.head['upperarm01' + S]
    rig.Rl['shoulder01' + S] = rot_between(arm, DOWN)          # arm straight down
    rig.solve()
    rig.Rl['upperarm01' + S] = rot_between(arm, rig.GR['shoulder01' + S].T @ DOWN)
    rig.solve()
    fore = rig.head['wrist' + S] - rig.head['lowerarm01' + S]
    rig.Rl['lowerarm01' + S] = rot_between(fore, rig.GR['upperarm02' + S].T @ DOWN)
    rig.solve()
    wr, k2, k5 = rig.head['wrist' + S], rig.head['finger2-1' + S], rig.head['finger5-1' + S]
    pn = norm(np.cross(k2 - wr, k5 - wr))
    if pn @ np.array([-0.5 * (1 if side == 'L' else -1), -1.0, 0.0]) < 0:
        pn = -pn
    for fi in (2, 3, 4, 5):
        # a few degrees of spread about the palm normal, so the gloves' fingers read as fingers
        # instead of fusing into one mass at viewmodel distance
        spread = (fi - 3.5) * 5.0
        for seg, ang in zip((1, 2, 3), curl):
            b = f'finger{fi}-{seg}{S}'
            r = rot_axis(np.cross(rig.tail[b] - rig.head[b], pn), math.radians(ang))
            if seg == 1:
                r = r @ rot_axis(pn, math.radians(spread))
            rig.Rl[b] = r
    # the thumb: swing it across the palm about the palm normal, then curl it. That one swing is
    # what opposition means here, and it puts the tip on the far side of the grip; a rotation about
    # the thumb's own bone would only twist it and leave it sticking out beside the shaft.
    for seg, ang in zip((1, 2, 3), thumb):
        b = f'finger1-{seg}{S}'
        # the root swings across the palm; the two joints beyond it curl round the shaft
        rig.Rl[b] = rot_axis(pn, math.radians(adduct)) if seg == 1 else \
            rot_axis(np.cross(rig.tail[b] - rig.head[b], pn), math.radians(ang))
    rig.solve()
    return pn

def skin(V, W, rig, sel):
    """Linear blend skinning of the selected vertices, in MakeHuman space (decimetres)."""
    idx = np.array(sorted(sel))
    P = np.zeros((len(idx), 3))
    ws = np.zeros(len(idx))
    pos = {v: k for k, v in enumerate(idx)}
    for b, lst in W.items():
        for i, w in lst:
            k = pos.get(i)
            if k is None:
                continue
            P[k] += w * (rig.GR[b] @ V[i] + rig.GT[b])
            ws[k] += w
    P /= np.maximum(ws, 1e-9)[:, None]
    return idx, P

def frame(axis, forward):
    e1 = norm(axis)
    e2 = norm(forward - e1 * float(forward @ e1))
    return np.stack([e1, e2, np.cross(e1, e2)], -1)

def to_mh(v):
    """Game weapon space (+x right, +y up, +z back, metres) -> MakeHuman (+x the character's left,
    +z forward, decimetres). Same flip models.js' sculpt() applies, run backwards."""
    v = np.asarray(v, float)
    out = np.stack([-v[..., 0], v[..., 1], -v[..., 2]], -1) * 10.0
    return out

# ---------------------------------------------------------------- weapon grip frames (game space, metres)
# c: a point on the shaft the hand closes around; a: the shaft's direction; r: the shaft's radius
# (the fingers close to r + a finger's thickness); e: where the forearm points from the wrist - the
# arm leaves the frame that way, and it alone fixes the roll of the hand about the shaft.
# The arms leave the frame the way models.js' sculpted hands do: the right forearm drops back and
# down (the elbow ends up out of the bottom-right corner), the left one back, down and out to the
# left. These vectors are the old hand's wrist->elbow directions, converted to game space.
# Measured off the meshes: the textured rifle's grip is the wrist of its buttstock (z +0.02..+0.10,
# 3.5 x 5 cm); its fore-end underside is at y +0.04..+0.06 around z -0.28. The two sculpted weapons
# share one pistol grip (models.js GRIP: 2.8 cm x 10 cm x 4 cm, raked 0.35 back per metre up) at
# (0, -0.078, +0.055), and the lance's body is a 6 x 7 x 26 cm box the left hand rests under.
RIFLE_R = dict(c=(-0.004, 0.014, 0.055), a=(0.0, 0.12, 1.0), r=0.022, e=(0.19, -0.45, 0.87))
RIFLE_L = dict(c=(0.000, 0.052, -0.300), a=(0.0, -0.05, 1.0), r=0.023, e=(-0.60, -0.46, 0.65))
PISTOL_R = dict(c=(0.000, -0.078, 0.072), a=(0.0, 1.0, 0.35), r=0.019, e=(0.20, -0.41, 0.87))
LANCE_L = dict(c=(0.000, 0.000, -0.070), a=(0.0, 0.0, 1.0), r=0.032, e=(-0.72, -0.51, 0.47))

WEAPONS = {
    'rifle': (('R', RIFLE_R), ('L', RIFLE_L)),
    'harpoon': (('R', PISTOL_R),),
    'lance': (('R', PISTOL_R), ('L', LANCE_L)),
}

# ---------------------------------------------------------------- material
def srgb(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)

def lin2srgb(a):
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)

def bake_material():
    """Copy the scanned neoprene into the game's three maps, tinted like a diver's glove."""
    diff = np.asarray(Image.open(os.path.join(CACHE, 'scuba_suede_diff.jpg')).convert('RGB'), np.float32) / 255
    nor = np.asarray(Image.open(os.path.join(CACHE, 'scuba_suede_nor.jpg')).convert('RGB'), np.float32)
    arm = np.asarray(Image.open(os.path.join(CACHE, 'scuba_suede_arm.jpg')).convert('RGB'), np.float32) / 255
    c = srgb(diff)
    # a neoprene glove: keep the weave and the nap, take the turquoise suede to a mid slate grey -
    # dark enough to read as wet neoprene, light enough that the fingers are not a silhouette
    lum = (c * np.array([0.25, 0.6, 0.15])).sum(2, keepdims=True)
    # The viewmodel sits in the water's shadow, so the glove has to be mid-toned to read at all -
    # but not so light that it merges with the rifle's pale wooden stock, so it takes a warm
    # grey-brown cast, like a worn neoprene glove.
    tinted = np.clip(lum * np.array([1.16, 0.98, 0.80], np.float32) * 1.9 + c * 0.22, 0, 1)
    # the arm is a tube of the same fabric: a little darker towards the cuff
    Image.fromarray((lin2srgb(tinted) * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, 'hands_c.jpg'), quality=92, optimize=True)
    Image.fromarray(np.clip(nor, 0, 255).astype(np.uint8)).save(os.path.join(OUT, 'hands_n.jpg'), quality=92, optimize=True)
    # occlusion (the nap self-shadows), roughness, metal - neoprene is a rough dielectric
    orm = np.stack([arm[:, :, 0] * 0.35 + 0.65, np.clip(arm[:, :, 1] * 0.55 + 0.42, 0, 1), np.zeros_like(arm[:, :, 0])], 2)
    Image.fromarray((np.clip(orm, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, 'hands_o.jpg'), quality=92, optimize=True)
    print('  material: hands_c.jpg hands_n.jpg hands_o.jpg')

# ---------------------------------------------------------------- mesh



def axis_of(pn, rig, S):
    wr = rig.world('wrist' + S, rig.head['wrist' + S])
    k3 = rig.world('finger3-1' + S, rig.head['finger3-1' + S])
    return norm(np.cross(pn, k3 - wr))

def ring_centre(pts, axis):
    """Centre of the circle that best fits `pts` in the plane perpendicular to `axis`."""
    e1 = norm(np.cross(axis, [0.0, 0.0, 1.0]) if abs(axis[2]) < 0.9 else np.cross(axis, [1.0, 0.0, 0.0]))
    e2 = np.cross(axis, e1)
    q = np.asarray(pts) - np.mean(pts, 0)
    x, y = q @ e1, q @ e2
    A = np.stack([x, y, np.ones_like(x)], 1)
    b = -(x * x + y * y)
    sol, *_ = np.linalg.lstsq(A, b, rcond=None)
    cx, cy = -sol[0] / 2, -sol[1] / 2
    return np.mean(pts, 0) + e1 * cx + e2 * cy

def mesh_from(idx, P, F):
    """Triangulate the selected quads, normals smoothed over the whole hand."""
    pos = {v: k for k, v in enumerate(idx)}
    tris = []
    for f in F:
        if not all(v in pos for v in f[:, 0]):
            continue
        p = [pos[v] for v in f[:, 0]]
        for k in range(1, len(p) - 1):
            tris.append((p[0], p[k], p[k + 1]))
    tri = np.array(tris)
    Q = P[tri]
    fn = np.cross(Q[:, 1] - Q[:, 0], Q[:, 2] - Q[:, 0])
    N = np.zeros_like(P)
    for k in range(3):
        np.add.at(N, tri[:, k], fn)
    ln = np.linalg.norm(N, axis=1, keepdims=True)
    N = np.where(ln > 1e-12, N / np.maximum(ln, 1e-12), 0)
    if (N * (P - P.mean(0))).sum() < 0:            # outward-facing
        N = -N
        tri = tri[:, ::-1]
    return dict(P=P, N=N, I=tri)

def cap(P, N, I, axis_pt, axis_dir, keep_side):
    """Close the open end of the arm with a fan so it never shows as a hole.

    Everything on the far side of the plane through `axis_pt` with normal `axis_dir` (the side
    `keep_side` points away from) is dropped, the rim is left in place, and a fan closes it."""
    d = (P - axis_pt) @ axis_dir * keep_side
    cut = d < 0
    if not cut.any():
        return P, N, I
    # drop triangles that have a vertex past the plane, then re-weld what is left
    keep = ~cut[I].any(1)
    I = I[keep]
    used = np.unique(I)
    rmap = np.full(len(P), -1, np.int64)
    rmap[used] = np.arange(len(used))
    P, N, I = P[used], N[used], rmap[I]
    # rim = edges used by exactly one triangle
    E = np.concatenate([I[:, [0, 1]], I[:, [1, 2]], I[:, [2, 0]]])
    Es = np.sort(E, 1)
    uniq, inv, cnt = np.unique(Es, axis=0, return_inverse=True, return_counts=True)
    rim = uniq[cnt == 1]
    if len(rim) < 3:
        return P, N, I
    # order the rim into a loop, then fan it from its centroid
    nb = {}
    for a, b in rim:
        nb.setdefault(int(a), []).append(int(b))
        nb.setdefault(int(b), []).append(int(a))
    start = int(rim[0, 0])
    loop, prev, cur = [start], -1, start
    while True:
        nxt = [v for v in nb[cur] if v != prev]
        if not nxt:
            break
        prev, cur = cur, nxt[0]
        if cur == start:
            break
        loop.append(cur)
    if len(loop) < 3:
        return P, N, I
    c = P[loop].mean(0)
    P = np.vstack([P, c[None, :]])
    N = np.vstack([N, -axis_dir[None, :] * keep_side])
    ci = len(P) - 1
    extra = []
    for k in range(len(loop)):
        a, b = loop[k], loop[(k + 1) % len(loop)]
        extra.append((a, b, ci))
    I = np.vstack([I, np.array(extra, np.int64)])
    return P, N, I


def vertex_ao(P, I, nrays=48, step_scale=0.6):
    """Ambient occlusion per vertex, by marching rays out through a voxel occupancy grid.

    The reason it matters here: a glove is a smooth surface, so without occlusion the creases
    between the fingers have nothing to darken them and the hand reads as one mitten. This is the
    cheap grid-march kind of AO (no BVH), which is plenty for a viewmodel at arm's length."""
    lo, hi = P.min(0), P.max(0)
    span = float((hi - lo).max())
    res = 96
    cell = span / res
    org = lo - cell
    dim = np.ceil((hi - lo) / cell).astype(int) + 2
    grid = np.zeros(tuple(dim), bool)
    # splat every triangle's corners and centroid into the grid: enough to close the surface
    tri = P[I]
    pts = np.concatenate([tri.reshape(-1, 3), tri.mean(1)])
    g = np.floor((pts - org) / cell).astype(int)
    ok = np.all((g >= 0) & (g < dim), axis=1)
    grid[g[ok, 0], g[ok, 1], g[ok, 2]] = True
    # fibonacci hemisphere around +z, then rotated onto each vertex normal
    k = np.arange(nrays) + 0.5
    phi = np.arccos(1 - k / nrays)            # 0..pi/2
    th = np.pi * (1 + 5 ** 0.5) * k
    H = np.stack([np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)], 1)
    N = np.zeros_like(P)
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    for j in range(3):
        np.add.at(N, I[:, j], fn)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    a = np.array([1.0, 0.0, 0.0]); b = np.array([0.0, 1.0, 0.0]); c = np.array([0.0, 0.0, 1.0])
    # a rotation taking +z to each normal, built once per vertex
    z = N
    ref = np.where(np.abs(z[:, 2:3]) < 0.9, c, a)
    x = np.cross(ref, z); x /= np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12)
    y = np.cross(z, x)
    ao = np.zeros(len(P))
    maxd = 0.030
    steps = int(maxd / (cell * step_scale))
    for d in range(nrays):
        dirs = x * H[d, 0] + y * H[d, 1] + z * H[d, 2]
        hit = np.zeros(len(P), bool)
        occ = np.zeros(len(P))
        for s in range(2, steps + 1):        # start clear of the splatted surface itself
            t = s * cell * step_scale
            q = np.floor((P + dirs * t - org) / cell).astype(int)
            ok = np.all((q >= 0) & (q < dim), axis=1)
            occ_here = np.zeros(len(P), bool)
            occ_here[ok] = grid[q[ok, 0], q[ok, 1], q[ok, 2]]
            new = occ_here & ~hit
            occ[new] = 1.0 / (1.0 + t * 60.0)     # near hits occlude more
            hit |= occ_here
        ao += occ
    ao /= nrays
    return np.clip(1.0 - ao * 0.9, 0.15, 1.0)

def write_bin(path, mesh):
    P, N, I, ao = mesh['P'], mesh['N'], mesh['I'], mesh['AO']
    nv = len(P)
    buf = bytearray(struct.pack('<II', nv, I.size))
    n8 = np.clip(np.round(N * 127), -127, 127).astype(np.int8)
    for k in range(nv):
        buf += struct.pack('<3f', float(P[k, 0]), float(P[k, 1]), float(P[k, 2]))
        buf += struct.pack('<4b', int(n8[k, 0]), int(n8[k, 1]), int(n8[k, 2]), 0)
        # the glove is sampled triplanar, so the uv slot is free: it carries this vertex's
        # ambient occlusion, which is what separates the fingers
        buf += struct.pack('<2H', int(ao[k] * 65535 + 0.5), 0)
    buf += I.astype('<u4').tobytes()
    open(path, 'wb').write(bytes(buf))
    print(f'  {os.path.basename(path)}: {nv} vertices, {I.size // 3} triangles, {len(buf) // 1024} kB')

# ---------------------------------------------------------------- driver

def build(weapon, V0, F, skel, W, preview=None):
    meshes = []
    for side, spec in WEAPONS[weapon]:
        rig = Rig(V0, skel)
        pn = pose_hand(rig, side, **RIGID)
        S = '.' + side
        sel = set()
        for b, lst in W.items():
            if not b.endswith(S):
                continue
            if b[:-2].startswith(('upperarm', 'lowerarm', 'wrist', 'metacarpal', 'finger')):
                sel |= {i for i, w in lst if w > 1e-3}
        idx, P = skin(V0, W, rig, sel)
        wr = rig.world('wrist' + S, rig.head['wrist' + S])
        el = rig.world('lowerarm01' + S, rig.head['lowerarm01' + S])
        k3 = rig.world('finger3-1' + S, rig.head['finger3-1' + S])
        joints = [rig.world(f'finger{i}-{seg}' + S, rig.head[f'finger{i}-{seg}' + S]) for i in (2, 3, 4, 5) for seg in (1, 2, 3)]
        axis = norm(np.cross(pn, k3 - wr))          # along the knuckle line = the grip tunnel
        # the axis of the ring the curled fingers make: a least-squares circle through their joints,
        # not their mean - the thumb-side gap biases a mean towards the palm
        centre = ring_centre(joints, axis)
        # place: the tunnel axis onto the weapon's shaft, the forearm onto `e`
        Fs = frame(axis, el - wr)
        Ft = frame(to_mh(spec['a']), to_mh(spec['e']))
        R = Ft @ Fs.T
        # The fist's tunnel is a little narrower than every one of these grips, and an open hand is
        # wider than a closed one. Rather than guess a curl per weapon, seat the hand so that the
        # middle phalanges (the part of the finger that takes the load) sit one finger-thickness
        # outside the shaft: slide the whole hand along the palm direction until that holds.
        palm_src = norm(np.mean(joints, 0) - wr)           # wrist is on the palm side
        palm_g = R @ palm_src
        palm_g = np.array([-palm_g[0], palm_g[1], -palm_g[2]])
        palm_g = norm(palm_g - np.array(spec['a']) * float(palm_g @ norm(np.array(spec['a'], float))))
        C = np.array(spec['c'], float)
        A = norm(np.array(spec['a'], float))
        mids_src = [rig.world(f'finger{i}-2' + S, rig.head[f'finger{i}-2' + S]) for i in (2, 3, 4, 5)]
        mids_g = np.array([R @ (q - centre) for q in mids_src])
        mids_g = np.stack([-mids_g[:, 0], mids_g[:, 1], -mids_g[:, 2]], -1) * 0.1
        rad = np.linalg.norm(mids_g - np.outer(mids_g @ A, A), axis=1)
        shift = (spec['r'] + 0.010) - float(np.mean(rad))
        P2 = (P - centre) @ R.T + to_mh(spec['c'] + palm_g * shift)
        P2 = np.stack([-P2[:, 0], P2[:, 1], -P2[:, 2]], -1) * 0.1   # -> game space, metres
        C = C + palm_g * shift
        # --- numeric grip check: each finger segment's distance from the shaft, in shaft radii
        ds = []
        for i in (2, 3, 4, 5):
            for seg in (1, 2, 3):
                q = rig.world(f'finger{i}-{seg}' + S, rig.head[f'finger{i}-{seg}' + S])
                q = (q - centre) @ R.T + to_mh(spec['c'])
                q = np.stack([-q[0], q[1], -q[2]]) * 0.1
                d = q - C
                ds.append(np.linalg.norm(d - A * float(d @ A)) / spec['r'])
        m = mesh_from(idx, P2, F)
        # close the top of the arm: the cut is at the shoulder, well above the frame, and capped so
        # a hole can never show if the viewmodel dips during a reload
        sh = rig.world('upperarm01' + S, rig.head['upperarm01' + S])
        sh_g = np.stack([-sh[0], sh[1], -sh[2]]) * 0.1
        wr_g = np.stack([-wr[0], wr[1], -wr[2]]) * 0.1
        arm_dir = norm(wr_g - sh_g)
        m['P'], m['N'], m['I'] = cap(m['P'], m['N'], m['I'], sh_g - arm_dir * 0.01, arm_dir, 1.0)
        m['AO'] = vertex_ao(m['P'], m['I'])
        meshes.append(m)
        print(f'  {weapon} {side}: {len(idx)} verts, {m["I"].size // 3} tris, '
              f'finger dist from shaft {min(ds):.2f}..{max(ds):.2f} x r, '
              f'bbox {m["P"].min(0).round(3)}..{m["P"].max(0).round(3)}')
        if preview:
            os.makedirs(preview, exist_ok=True)
            write_bin(os.path.join(preview, f'{weapon}-{side}.bin'), m)
    P = np.vstack([m['P'] for m in meshes])
    N = np.vstack([m['N'] for m in meshes])
    AO = np.concatenate([m['AO'] for m in meshes])
    I = []
    base = 0
    for m in meshes:
        I.append(m['I'] + base)
        base += len(m['P'])
    return dict(P=P, N=N, I=np.vstack(I), AO=AO)

def main():
    fetch()
    V0, VT, F = load_obj()
    skel = json.load(open(os.path.join(CACHE, 'default.mhskel')))
    W = json.load(open(os.path.join(CACHE, 'default_weights.mhw')))['weights']
    only = sys.argv[sys.argv.index('--weapon') + 1] if '--weapon' in sys.argv else None
    preview = sys.argv[sys.argv.index('--preview') + 1] if '--preview' in sys.argv else None
    names = {'rifle': 'hands0', 'harpoon': 'hands1', 'lance': 'hands2'}
    for weapon in ('rifle', 'harpoon', 'lance'):
        if only and weapon != only:
            continue
        print(weapon)
        m = build(weapon, V0, F, skel, W, preview)
        write_bin(os.path.join(OUT, names[weapon] + '.bin'), m)
    bake_material()

if __name__ == '__main__':
    main()
