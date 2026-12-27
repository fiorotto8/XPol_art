"""The six shots, drawn by Blender from the simulated events of visualization/events.py.

One meaning per colour: pink is the electric field of the X-rays (polarization), gold is electrons,
cyan is what the detector measures. scripts/render_all.py runs this file:

    blender -b --factory-startup -P visualization/shots.py -- SHOT EVENTS.npz FOLDER WIDTH HEIGHT FPS SAMPLES PART PARTS [SECOND ...]
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from visualization import stage as B  # noqa: E402
from visualization import story  # noqa: E402
from visualization.stage import TAU, ease, mix, orbit, pulse, rgba, unit  # noqa: E402

GOLD, PINK, CYAN = np.array((1.0, 0.62, 0.22)), np.array((1.0, 0.16, 0.50)), np.array((0.20, 0.85, 1.0))
AMBER, PALE, NIGHT = (1.0, 0.33, 0.035), np.array((0.42, 0.60, 1.0)), (0.0022, 0.0042, 0.012)
S, PITCH = 20.0, 0.050 * 20.0              # Blender units per millimetre; pixel pitch in Blender units
RING, BINS, TILE, BASE = 15.0, 72, 0.17, 0.8   # the histogram ring: radius, bins, height of one photon, foot


def lens(landscape, portrait):
    """A tall frame sees less width at the same focal length, so each shot names both."""
    r = B.bpy.context.scene.render
    return portrait if r.resolution_y > r.resolution_x else landscape


def flat(angle, length=1.0):
    return np.stack([np.cos(angle) * length, np.sin(angle) * length, 0 * np.asarray(angle)], -1)


def dust(n, box, low, high, seed=4):
    """A few faint motes that give the empty space some depth."""
    where = np.random.default_rng(seed).uniform((-box, -box, low), (box, box, high), (n, 3))
    motes = B.Points("Dust", n, B.additive("Dust", soft=True))
    return lambda t, level=1.0: motes.set(where + 0.35 * np.sin(0.4 * t + where[:, ::-1]), 0.16,
                                          rgba((0.30, 0.50, 1.0), np.full(n, 0.14 * level)))


def packet(name, across, along, amplitude=2.0, length=2.9, wave=2.3, strength=3.2, radius=0.055):
    """An X-ray drawn as a short wave whose electric field swings along `across`."""
    n = 500
    curve = B.Lines(name, 1, n, B.additive(name, strength))
    comb = B.Lines(name + "Comb", 150, 2, B.additive(name + "Comb", 0.9))
    s = np.linspace(-7 * length / 2.9, 7 * length / 2.9, n)
    j = np.linspace(0, n - 1, 150).astype(int)

    def draw(centre, level=1.0, until=np.inf):
        """until: distance along the ray, measured from the packet centre, where the photon is absorbed."""
        env = np.exp(-(s / length) ** 2) * (s < until) * level
        axis = np.asarray(centre) + s[:, None] * along
        p = axis + (amplitude * env * np.sin(TAU * s / wave))[:, None] * across
        curve.set(p, radius, rgba(PINK, env))
        comb.set(np.stack([axis[j], p[j]], 1), radius / 3, rgba(PINK, np.stack([env[j], env[j]], 1) * 0.6))
    return draw


def floor(radius, clear=12.0, fade=50.0):
    """Hexagonal readout pixels that fade into the dark; returns the pixel centres and a function to light them."""
    k = int(radius / PITCH * 1.2)
    q, r = np.meshgrid(np.arange(-k, k + 1), np.arange(-k, k + 1))
    c = np.stack([PITCH * (q + r / 2), PITCH * math.sqrt(3) / 2 * r], -1).reshape(-1, 2)
    c = c[np.hypot(*c.T) < radius]
    n = len(c)
    ring = flat(np.radians(30 + 60 * np.arange(6)), PITCH / math.sqrt(3))[:, :2]
    v = np.concatenate([np.dstack([c[:, None] + 0.90 * ring, np.zeros((n, 6))]),
                        np.dstack([c[:, None] + 0.94 * ring, np.full((n, 6), -0.35)])], 1).reshape(-1, 3)
    f = [tuple(range(12 * i, 12 * i + 6)) for i in range(n)]
    f += [(12 * i + a, 12 * i + a + 6, 12 * i + (a + 1) % 6 + 6, 12 * i + (a + 1) % 6) for i in range(n) for a in range(6)]

    def build(m):
        body = m("BsdfPrincipled", Base_Color=(0.045, 0.075, 0.15), Metallic=0.55, Roughness=0.42,
                 Emission_Color=m("Attribute", attribute_name="col", out="Color"),
                 Emission_Strength=m("Attribute", attribute_name="col", out="Alpha"))
        away = m("VectorMath", m("NewGeometry", out="Position"), operation="LENGTH", out="Value")
        return m("MixShader", m("MapRange", away, clear, fade, 0.0, 1.0, interpolation_type="SMOOTHSTEP"),
                 body, m("Emission", NIGHT, 1.0))
    data = B.mesh("Pixels", v, f, B.material("Pixel", build)).data
    data.attributes.new("col", "FLOAT_COLOR", "POINT")

    def glow(level):
        data.attributes["col"].data.foreach_set("color", np.repeat(np.float32(rgba(AMBER, level)), 12, 0).ravel())
        data.update_tag()
    return c, glow


def volume(name, n):
    """Electrons as a glowing volume: near ones are bright and pale, far ones deep amber, with a soft haze around all."""
    dots = B.Points(name, n, B.additive(name, soft=True))
    haze = B.Points(name + "Haze", n, B.additive(name + "Haze", soft=True))

    def draw(centre, offset, level, fog, extra=0.0):
        eye = np.array(B.bpy.context.scene.camera.matrix_world.translation) - centre
        depth = np.clip(0.5 + offset @ unit(eye) / 11, 0, 1)
        tone = mix((1.0, 0.26, 0.04), (1.0, 0.76, 0.42), depth[:, None])
        dots.set(centre + offset, (level > 0) * (0.045 + 0.065 * depth + 0.06 * extra), rgba(tone, level * (0.10 + 1.15 * depth**2 + extra)))
        haze.set(centre + offset, 1.0 * (level > 0), rgba((1.0, 0.34, 0.07), level * fog))
    return draw


def nearest(centres, points):
    return np.array([np.argmin(np.hypot(*(centres - p).T)) for p in points])


def room():
    """The dark detector: two cool lamps and a readout floor that can reflect."""
    B.new_scene(SIZE, SAMPLES, exposure=0.2, rays=True)
    B.world(NIGHT)
    B.light("AREA", (-34, -30, 40), 6500, (0.42, 0.62, 1.0), size=60, target=(0, 0, 0))
    B.light("AREA", (6, -46, 14), 900, (0.55, 0.38, 1.0), size=30, target=(0, 0, 0)).data.specular_factor = 0.0


# ---------------------------------------------------------------- 1
def polarized_source():
    """A pulsar wind nebula: synchrotron X-rays swing across the magnetic field. Artistic, not to scale."""
    B.new_scene(SIZE, SAMPLES, exposure=0.1, bloom=(0.9, 0.6, 0.65))
    B.world(NIGHT)
    rng = np.random.default_rng(7)
    tilt = math.radians(20)
    spin, side, front = np.array((math.sin(tilt), 0, math.cos(tilt))), np.array((math.cos(tilt), 0, -math.sin(tilt))), np.array((0, -1.0, 0))

    def ringward(angle, r, h=0.0):
        """A point of the equatorial wind: radius r at an angle from the front, height h along the spin axis."""
        a, r, h = np.broadcast_arrays(*map(np.asarray, (angle, r, h)))
        return (r * np.cos(a))[..., None] * front + (r * np.sin(a))[..., None] * side + h[..., None] * spin

    n = 30000
    angle, start, lift, seed = rng.uniform(0, TAU, n), rng.random(n), rng.normal(size=n), rng.random((n, 3))
    knots = sum(np.sin(k * angle + p) / k for k, p in ((3, 1.0), (7, 2.3), (13, 0.4), (29, 5.1)))
    wind = B.Points("Wind", n, B.additive("Wind", 0.5, soft=True))
    m = 5000
    jet_s, jet_a, jet_r, sign = rng.random(m), rng.uniform(0, TAU, m), np.abs(rng.normal(size=m)), rng.choice((-1, 1), m)
    jets = B.Points("Jets", m, B.additive("Jets", 0.5, soft=True))
    sky = B.Points("Sky", 900, B.additive("Sky", 1.6, soft=True))
    sky.set(260 * unit(rng.normal(size=(900, 3))), rng.uniform(0.25, 0.8, 900), rgba((0.7, 0.8, 1.0), rng.random(900) ** 3))
    star = B.Points("Star", 3, B.additive("Star", 3.0, soft=True))
    star.set(np.zeros((3, 3)), (0.5, 1.4, 4.5), rgba((0.55, 0.72, 1.0), np.array((3.0, 0.8, 0.06))))

    radii = np.array((3.2, 4.4, 5.7, 7.0, 8.3, 9.6))
    field = B.Lines("Field", len(radii), 721, B.additive("Field", 1.0))
    round_ = np.linspace(0, TAU, 721)
    field_at = np.stack([ringward(round_, r) for r in radii])

    # electrons spiral along the field (gold), with their recent path behind them
    e, tail = 14, 2.6
    lane, first, turn, back = rng.integers(2, 5, e), rng.permutation(np.linspace(-1.5, 1.1, e)), rng.uniform(0, TAU, e), np.linspace(tail, 0, 200)
    heads = B.Points("Electrons", e, B.additive("Electrons", 2.6, soft=True))
    trails = B.Lines("Trails", e, 200, B.additive("Trails", 1.6))

    def spiral(t):
        a = first[:, None] + (0.105 * (np.asarray(t) - 6.0))[None]
        g = turn[:, None] + 8.0 * np.asarray(t)[None]
        r = radii[lane][:, None]
        return ringward(a, r + 0.21 * np.cos(g), 0.21 * np.sin(g))

    # X-rays from the front of the 7.0 ring, where the field runs across the picture: E = spin axis
    spot, gap = 7.0 * front, 1.75
    waves = [packet(f"X{i}", spin, front, amplitude=0.62, length=1.05, wave=0.72, strength=2.6, radius=0.02) for i in range(6)]
    axis = B.Lines("Swing", 1, 2, B.additive("Swing", 4.0))

    def update(t):
        a, b = ease(t, 2.2, 7.2), ease(t, 7.8, 11.4)
        target = mix(mix((0, 0, 0), spot + (0, 0.6, 0), a), spot + (0, -3.4, 0.2), b)
        eye = mix(mix((-7, -29 + 0.5 * t, 10.5), (-2.4, -14.6, 3.3), a), spot + (8.6, -8.4, 2.5), b)
        B.look(eye, target, lens(42, mix(30, 25, b)), focus=mix(mix((0, 0, 0), spot, a), spot + (0, -3, 0), b), fstop=mix(1.4, 0.55, a))
        life = (start + 0.035 * t) % 1.0
        r = 1.6 + 9.6 * life
        level = np.sin(np.pi * life) ** 0.7 * np.clip(0.55 + 0.45 * knots, 0.08, 1.5) * (0.10 + 2.0 * np.exp(-((r - 3.0) / 0.35) ** 2) + 1.25 * np.exp(-((r - 6.8) / 1.5) ** 2))
        tint = mix((0.62, 0.78, 1.0), (0.22, 0.20, 1.0), np.clip((r - 2.5) / 7, 0, 1)[:, None])
        near = np.clip(np.linalg.norm((p := ringward(angle + 0.9 / r * 0.35 * t, r, lift * (0.03 + 0.012 * r**2))) - eye, axis=1) / 5.0, 0, 1) ** 2
        wind.set(p, 0.045 + 0.07 * seed[:, 0], rgba(tint, 0.75 * level * near))
        s = (jet_s + 0.06 * t) % 1.0
        width = (0.10 + 0.55 * s) * jet_r * 0.6
        bend = 0.5 * s**2 * np.sin(3 * s + 0.6)
        jets.set((sign * (0.5 + 10.5 * s))[:, None] * spin + ((width * np.cos(jet_a) + bend)[:, None] * side + (width * np.sin(jet_a))[:, None] * front),
                 0.09, rgba((0.45, 0.58, 1.0), 0.5 * (1 - s) ** 1.5 * np.minimum(6 * s, 1)))
        flow = 0.65 + 0.35 * np.sin(14 * round_[None] - 1.6 * t + radii[:, None])
        field.set(field_at, 0.012, rgba(PALE, flow * (0.10 + 0.55 * ease(t, 3.0, 6.0) * (1 - 0.4 * b))))
        on = ease(t, 3.6, 5.2) * (1 - 0.55 * ease(t, 9.0, 10.5))
        heads.set(spiral(np.array([t]))[:, 0], 0.13, rgba(GOLD, np.full(e, 1.5 * on)))
        trails.set(spiral(t - back), 0.014, rgba(GOLD, np.broadcast_to(on * (1 - back / tail) ** 1.2, (e, 200))))
        for i, wave in enumerate(waves):
            s = 1.9 * (t - 8.3 - gap * i)
            wave(spot + s * front, ease(s, -0.6, 1.2), until=np.inf)
        reach = 1.5 * ease(t, 10.4, 11.4)
        axis.set(spot + (0, -3.4, 0) + np.outer((-reach, reach), spin), 0.022, rgba(PINK, np.full((1, 2), 0.8 * ease(t, 10.4, 11.0))))
    return update


# ---------------------------------------------------------------- 2
def emission_cloud():
    """Thousands of electrons from one kind of atom; the swing of the field is along x."""
    B.new_scene(SIZE, SAMPLES, exposure=0.15)
    B.world(NIGHT)
    motes = dust(260, 16, -12, 14)
    way, radius, energies = Z["sweep_direction"].astype(float), Z["sweep_radius"].astype(float), Z["energies"]
    n, globe, size = way.shape[1], 5.0, 7.2
    absorb, morph = 1.8, 7.4
    wave = packet("X", np.array((1.0, 0, 0)), np.array((0, 0, -1.0)))
    atom = B.Points("Atom", 3, B.additive("Atom", 2.0, soft=True))
    draw = volume("Electrons", n)
    flights = B.Lines("Flights", n, 2, B.additive("Flights", 1.1))
    swing = B.Lines("Swing", 1, 2, B.additive("Swing", 3.0))
    down = B.Lines("Ray", 1, 2, B.additive("Ray", 1.0))
    born = absorb + 0.1 + 5.0 * (np.arange(n) / n) ** (1 / 3.2)

    def update(t):
        c = ease(t, morph, morph + 1.7)
        orbit((0, 0, mix(0, -1.2, ease(t, 9.6, 13.4))), 31, -72 - 36 * ease(t, -3, 17), 9 - 6 * ease(t, 8.5, 12),
              lens=lens(50, 33), focus=(0, 0, 0), fstop=1.2)
        motes(t)
        wave((0, 0, 11.0 * (absorb - t)), until=11.0 * (absorb - t))
        flash = pulse(t, absorb, 0.35)
        atom.set(np.zeros((3, 3)), (0.18, 0.55, 2.6), rgba((0.72, 0.84, 1.0), np.array((2.0, 0.6 + 2 * flash, 0.05 + 0.5 * flash))))
        # the same random numbers at every energy, so each electron keeps its identity while the cloud leans
        k = np.interp(story.energy_kev(t), energies, np.arange(len(energies)))
        i = min(int(k), len(energies) - 2)
        d = unit(mix(way[i], way[i + 1], k - i))
        r = mix(globe * (1 - (1 - np.clip((t - born) / 0.45, 0, 1)) ** 2), size * mix(radius[i], radius[i + 1], k - i), c)
        age = t - born
        shown = age > 0
        fresh = np.exp(-np.maximum(age, 0) / 0.35)
        pos = d * r[:, None]
        busy = min(1.0, 90 / max((shown * (age < 0.45)).sum(), 1)) ** 0.75
        draw(np.zeros(3), pos, shown * 1.0, 0.0045 * c, 2.0 * fresh * busy)
        flights.set(np.stack([d * np.maximum(r - 2.4, 0)[:, None], pos], 1), 0.016,
                    rgba(GOLD, np.stack([0 * age, shown * busy * np.exp(-np.maximum(age, 0) / 0.22)], 1) * (1 - c)))
        reach = 8.2 * ease(t, absorb + 0.3, absorb + 1.6)
        swing.set([[(-reach, 0, 0), (reach, 0, 0)]], 0.030, rgba(PINK, np.full((1, 2), 0.55 * ease(t, absorb + 0.3, absorb + 1.2))))
        down.set([[(0, 0, 8.5), (0, 0, -8.5)]], 0.016, rgba(PALE, np.array([[0.0, 0.7]]) * ease(t, 9.6, 10.6)))
    return update


# ---------------------------------------------------------------- 3
def one_photon():
    """One X-ray becomes one line. Every gold dot is one freed electron of the simulated event."""
    room()
    absorb, track, drift, answer = 2.2, 3.5, 5.5, 8.4
    height, origin = float(Z["one_height"]) * S, np.append(Z["one_start"] * S, 0.0)
    lamp = B.light("POINT", (0, 0, height), 0, (0.7, 0.9, 1.0), size=0.6)
    rng = np.random.default_rng(4)
    motes = dust(350, 30, 1, height + 16)
    wave = packet("X", flat(float(Z["evpa"])), np.array((0, 0, -1.0)))
    cloud = volume("Cloud", len(Z["cloud"]))
    phase = rng.uniform(0, TAU, (len(Z["cloud"]), 3))

    photo, auger = Z["one_photo"] * S, Z["one_auger"] * S
    path = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(photo, axis=0), axis=1))])
    born = np.concatenate([track + 1.5 * path / path[-1], track + 0.1 * rng.random(len(auger))])
    home = np.concatenate([photo, auger]) + (0, 0, height)
    n = len(home)
    dots, halo = B.Points("Electrons", n, B.emitter("Electron", 5.0)), B.Points("Halo", n, B.additive("Halo", 0.55, soft=True))
    head = B.Points("Head", 1, B.emitter("Head", 14.0))
    rain = B.Lines("Rain", n, 2, B.additive("Rain", 0.55))
    grid, walk = np.linspace(0, 1, 41), np.cumsum(rng.normal(size=(n, 41, 2)), 1) / math.sqrt(41)
    walk -= walk[:, :1]
    final, speed = Z["one_hits"] * S, height / 2.1

    centre, glow = floor(78)
    where = nearest(centre, Z["one_pixels"] * S)
    owner = nearest(Z["one_pixels"] * S, final)
    share = (Z["one_charge"] / np.bincount(owner, minlength=len(where)))[owner]
    line = B.Lines("Angle", 1, 2, B.additive("Angle", 6.0))
    u = flat(float(Z["one_phi"]))

    def update(t):
        a, b = ease(t, drift - 0.8, 7.6), ease(t, answer - 0.6, 11.0)
        target = mix(mix((-1.7, 1.3, height - 1.6 + 2.2 * (1 - ease(t, 0.8, track))), (-2.2, 1.6, 0.0), a), (-1.6, 1.2, 0.0), b)
        away = mix(44 - 18 * ease(t, 0.6, track + 0.4), 30, a) + 9 * math.exp(-((t - 6.5) / 0.9) ** 2)
        orbit(target, away, 78 - 22 * ease(t, -2, drift + 1) - 8 * a - 10 * b, mix(mix(7, 38, a), 58, b), lens=lens(50, 34),
              focus=mix((0, 0, height), (-3.0, 2.2, 0), a), fstop=mix(0.5, 1.6, b))
        motes(t)
        # nothing passes the vertex: absorption takes the whole photon
        front = 11.0 * (absorb - t)
        wave((0, 0, height + front), until=front)
        lamp.data.energy = 9000 * pulse(t, absorb, 0.22) + 500 * pulse(t, track, 0.5)
        bloom = ease(t, absorb, absorb + 0.9) * (1 - 0.93 * ease(t, track - 0.1, track + 0.9)) * (1 - ease(t, 4.9, drift))
        cloud(np.array((0, 0, height)), 5.2 * ease(t, absorb - 0.1, absorb + 0.9) * Z["cloud"] + 0.04 * np.sin(1.7 * t + phase),
              np.full(len(phase), 0.42 * bloom), 0.0025)

        # drift: one speed for all, so the track keeps its shape and only blurs
        fallen = np.minimum(speed * np.maximum(t - drift, 0) * ease(t, drift - 0.4, drift + 0.6), home[:, 2])
        done = fallen / home[:, 2]
        wander = np.stack([[np.interp(done[i], grid, walk[i, :, c]) - done[i] * walk[i, -1, c] for c in (0, 1)] for i in range(n)])
        xy = home[:, :2] + (final - home[:, :2]) * np.sqrt(done)[:, None] + 0.35 * wander
        pos = np.column_stack([xy, home[:, 2] - fallen + 0.05])
        landed = done > 0.999
        shown = (t >= born) * ~landed
        pop = 1 + 1.6 * np.exp(-np.maximum(t - born, 0) / 0.12)
        dots.set(pos, 0.042 * pop * shown, rgba(GOLD, shown))
        halo.set(pos, 0.34 * pop * shown, rgba(GOLD, shown * 0.5))
        s = np.interp(t, [track, track + 1.5], [0, path[-1]])
        on = float(track <= t < track + 1.5)
        head.set([[np.interp(s, path, home[:len(photo), c]) for c in range(3)]], 0.10 * on, rgba((1.0, 0.92, 0.75), np.array([on])))
        rain.set(np.stack([pos + np.minimum(fallen, 5.0)[:, None] * (0, 0, 1), pos], 1), 0.013,
                 rgba(GOLD, np.stack([0 * done, 0.55 * (1 - ease(t, 7.8, 8.8)) * (done > 0)], 1)))

        # each electron adds its amplified charge when it lands; brightness is linear in charge
        land = drift + 0.18 + home[:, 2] / speed
        level = np.zeros(len(centre))
        level[where] = np.bincount(owner, share * landed * (1 + 2.5 * np.exp(-np.maximum(t - land, 0) / 0.18)), len(where))
        glow(3.4 * level / Z["one_charge"].max())
        reach = 7.5 * ease(t, answer, answer + 0.8)
        line.set(origin + (0, 0, 0.3) + np.outer((-reach, reach), u), 0.045, rgba(CYAN, np.full((1, 2), ease(t, answer, answer + 0.3))))
    return update


# ---------------------------------------------------------------- 4, 5, 6: the histogram ring
def crest(psi, amplitude, count):
    """The expected histogram: height above the floor around the ring, for the simulated detector response."""
    a = np.linspace(0, TAU, 361)
    return np.column_stack([flat(a, RING)[:, :2], BASE + TILE * count / BINS * (1 + amplitude * np.cos(2 * (a - psi)))])


def modulation(phi):
    z = 2 * np.mean(np.exp(2j * phi))
    return abs(z), np.angle(z) / 2


def many_photons():
    """Forty-four unselected tracks, then 2400 angles stacked around a ring."""
    room()
    motes = dust(300, 45, 1, 30)
    psi = float(Z["evpa"])
    drawn, count = len(Z["drawn_phi"]), len(Z["angles"])
    centre, glow = floor(92, clear=40, fade=86)
    # places on the detector: the first event near the lens, the others spread around it
    rng = np.random.default_rng(12)
    k = np.arange(drawn)
    place = flat(k * 2.39996 + 0.6, 10.2 * np.sqrt(k + 0.15))[:, :2] + rng.normal(size=(drawn, 2)) * 1.2
    place = centre[nearest(centre, place)]
    pixels, owner, charge = [], [], []
    for i, event in enumerate(Z["drawn_pixels"]):
        event = event[~np.isnan(event[:, 0])]
        pixels.append(nearest(centre, event[:, :2] * S + place[i]))
        owner.append(np.full(len(event), i))
        charge.append(event[:, 2] / event[:, 2].max())
    pixels, owner, charge = map(np.concatenate, (pixels, owner, charge))
    middle = centre[pixels[owner == 0]].mean(0)
    arrive = 0.7 + 4.2 * (k / drawn) ** 0.62
    streaks = B.Lines("Xrays", drawn, 2, B.additive("Xrays", 1.6))

    phi = Z["angles"] + np.pi * np.random.default_rng(4).integers(0, 2, count)     # an axis has no arrow: pick a side
    slot = np.floor((phi % TAU) / TAU * BINS).astype(int)
    rank = np.zeros(count)
    for b in range(BINS):
        rank[slot == b] = np.arange((slot == b).sum())
    around = (slot + 0.5) / BINS * TAU
    seat = np.column_stack([flat(around, RING)[:, :2], BASE + TILE * (rank + 0.5)])
    half = flat(around + np.pi / 2, 0.40 * TAU * RING / BINS)
    tiles = B.Lines("Angles", count, 2, B.additive("Angles", 1.0))
    launch = np.concatenate([5.4 + 1.3 * k / drawn, 7.4 + 3.6 * (np.arange(count - drawn) / (count - drawn)) ** 0.7])
    flight = np.where(np.arange(count) < drawn, 1.5, 0.7)
    source = np.column_stack([np.concatenate([place + Z["drawn_start"] * S, seat[drawn:, :2]]),
                              np.concatenate([np.full(drawn, 0.3), seat[drawn:, 2] + 11])])
    reach = flat(np.concatenate([Z["drawn_phi"], around[drawn:] + np.pi / 2]), np.where(np.arange(count) < drawn, 6.5, 0.40 * TAU * RING / BINS))
    mu, _ = modulation(Z["angles"])
    curve = B.Lines("Curve", 1, 361, B.additive("Curve", 3.2))
    axis = B.Lines("Polarization", 1, 2, B.additive("Polarization", 5.0))

    def update(t):
        a, b = ease(t, 0.4, 5.0), ease(t, 5.2, 9.0)
        orbit(mix(mix((*middle, 0), (0, 0, 0), a), (0, 0, 1.6), b), mix(mix(38, 96, a), 73, b),
              62 - 16 * ease(t, -2, 9) - 14 * ease(t, 8, 18), mix(mix(48, 62, a), 40, b), lens=lens(50, 34), focus=(0, 0, 0), fstop=5.0)
        motes(t)
        age = t - arrive
        z = 60 * (0.12 - age)
        streaks.set(np.stack([np.column_stack([place, np.maximum(z + 16, 0.1)]), np.column_stack([place, np.maximum(z, 0.1)])], 1), 0.05,
                    rgba(PINK, np.stack([0 * age, 1.0 * (age > -0.5) * (age < 0.4)], 1)))
        level = np.zeros(len(centre))
        lit = (age > 0.12) * (1 + 1.8 * np.exp(-np.maximum(age - 0.12, 0) / 0.2)) * (1 - 0.985 * ease(t, 5.6, 7.8))
        np.maximum.at(level, pixels, 3.2 * charge * lit[owner])
        glow(level)
        x = np.clip((t - launch) / flight, 0, 1)
        x = np.where(np.arange(count) < drawn, x * x * (3 - 2 * x), 1 - (1 - x) ** 2)[:, None]
        pos = mix(source, seat, x) + (0, 0, 1) * (np.arange(count) < drawn)[:, None] * 9 * x * (1 - x)
        arm = mix(reach, half, x)
        found = np.where(np.arange(count) < drawn, np.concatenate([ease(t, 0, 1) * np.clip((age - 0.35) / 0.4, 0, 1), np.ones(count - drawn)]), t > launch)
        arm = arm * np.where(np.arange(count) < drawn, found, 1.0)[:, None]
        fresh = np.exp(-np.maximum(t - launch - flight, 0) / 0.3) * (x[:, 0] >= 1)
        tone = np.where(np.arange(count) < drawn, mix(2.6, 0.42, x[:, 0]), 0.42) + 0.8 * fresh
        tiles.set(np.stack([pos - arm, pos + arm], 1), mix(0.055, 0.07, x), rgba(CYAN, (found * tone)[:, None] * np.ones((1, 2))))
        curve.set(crest(psi, mu, count), 0.06, rgba((0.80, 0.97, 1.0), np.full((1, 361), 0.8 * ease(t, 11.4, 12.4))))
        far = (RING + 4) * ease(t, 12.5, 13.6)
        axis.set([-flat(psi, far) + (0, 0, 0.4), flat(psi, far) + (0, 0, 0.4)], 0.085, rgba(PINK, np.full((1, 2), 0.95 * ease(t, 12.5, 13.0))))
    return update


def ring_of_angles(duration, angle, polarization):
    """X-rays rain through the ring, each with its own swing; the same 2400 simulated photons make the bars.

    A beam of polarization degree P is P parts fully polarized along psi and 1 - P parts with random directions.
    """
    room()
    motes = dust(300, 45, 1, 30)
    centre, glow = floor(80, clear=26, fade=72)
    glow(np.zeros(len(centre)))
    rng = np.random.default_rng(21)
    offset = Z["angles"] - float(Z["evpa"])                  # measured minus true direction, from the simulation
    count = len(offset)
    mu, _ = modulation(offset)
    # stratified: at every P the polarized share is right for the bars and for the drawn X-rays alike
    threshold, own = (rng.permutation(count) + 0.5) / count, rng.uniform(-np.pi / 2, np.pi / 2, count)
    shown = 150
    threshold[:shown] = (rng.permutation(shown) + 0.5) / shown
    around = (np.arange(BINS) + 0.5) / BINS * TAU
    foot = np.column_stack([flat(around, RING)[:, :2], np.full(BINS, BASE)])
    bars = B.Lines("Bars", BINS, 12, B.additive("Bars", 0.75))
    caps = B.Lines("Caps", BINS, 2, B.additive("Caps", 2.0))
    half = flat(around + np.pi / 2, 0.40 * TAU * RING / BINS)
    curve = B.Lines("Curve", 1, 361, B.additive("Curve", 2.6))
    axis = B.Lines("Polarization", 1, 2, B.additive("Polarization", 5.0))
    k = np.arange(shown)
    where = flat(k * 2.39996, 11.2 * np.sqrt((k + 0.5) / shown))
    phase, beat = (rng.permutation(shown) + 0.5) / shown, rng.uniform(0, TAU, shown)
    rods = B.Lines("Swings", shown, 2, B.additive("Swings", 1.3))
    beads = B.Points("Fields", shown, B.additive("Fields", 2.2, soft=True))
    up = np.linspace(0, 1, 12)

    def update(t):
        turn = TAU * t / duration
        orbit((0, 0, 1.6), 75, 44 + 7 * math.sin(turn), 33 + 2 * math.cos(turn), lens=lens(50, 34), focus=(0, 0, 4), fstop=5.0)
        motes(TAU / 0.4 * t / duration)                      # one full period per loop
        psi, p = angle(t), polarization(t)
        # a photon that loses the common direction turns smoothly to its own while P passes its threshold
        mine = own * np.clip((threshold - p) / 0.06 + 0.5, 0, 1)
        phi = psi + mine + offset
        f = (phi % np.pi) / np.pi * (BINS // 2) - 0.5        # each angle shared by its two nearest bins, so bars move smoothly
        i, g = np.floor(f).astype(int), f - np.floor(f)
        h = np.bincount(i % (BINS // 2), 1 - g, BINS // 2) + np.bincount((i + 1) % (BINS // 2), g, BINS // 2)
        h = TILE * np.tile(h, 2) / 2                         # an axis has no arrow: half on each side
        top = foot + h[:, None] * (0, 0, 1)
        bars.set(foot[:, None] + (h[:, None] * up)[..., None] * (0, 0, 1), 0.36 * TAU * RING / BINS,
                 rgba(CYAN, np.broadcast_to(0.10 + 0.42 * up**1.5, (BINS, 12))))
        caps.set(np.stack([top - half, top + half], 1), 0.07, rgba(CYAN, np.full((BINS, 2), 0.9)))
        curve.set(crest(psi, mu * p, count), 0.05, rgba((0.80, 0.97, 1.0), np.full((1, 361), 0.55)))
        far = RING + 4
        axis.set([-flat(psi, far) + (0, 0, 0.4), flat(psi, far) + (0, 0, 0.4)], 0.085, rgba(PINK, np.full((1, 2), 0.95 * p)))
        fall = (phase + 3 * t / duration) % 1.0
        level = np.sin(np.pi * fall) ** 0.8
        pos = where + (0, 0, 1) * (13.0 * (1 - fall) + 0.6)[:, None]
        arm = flat(psi + mine[:shown], 1.15)
        rods.set(np.stack([pos - arm, pos + arm], 1), 0.030, rgba(PINK, (0.75 * level)[:, None] * np.ones((1, 2))))
        beads.set(pos + arm * np.sin(TAU * 12 * t / duration + beat)[:, None], 0.24, rgba(PINK, 1.3 * level))
    return update


def polarization_angle():
    """Half a turn brings an axis back to itself, so the clip loops."""
    duration = story.SHOTS["5_polarization_angle"][0]
    return ring_of_angles(duration, lambda t: float(Z["evpa"]) + np.pi * t / duration, lambda t: 1.0)


def polarization_degree():
    return ring_of_angles(story.SHOTS["6_polarization_degree"][0], lambda t: float(Z["evpa"]), story.degree)


if __name__ == "__main__":
    name, events, folder, width, height, fps, SAMPLES, part, parts, *seconds = sys.argv[sys.argv.index("--") + 1:]
    SIZE, SAMPLES, fps, folder = (int(width), int(height)), int(SAMPLES), int(fps), Path(folder)
    Z = dict(np.load(events))
    draw = globals()[name.split("_", 1)[1]]()
    if seconds:
        B.render(draw, map(float, seconds), [folder / f"{name}_{float(s):05.2f}.png" for s in seconds])
    else:
        frames = range(int(part), round(story.SHOTS[name][0] * fps), int(parts))
        B.render(draw, [f / fps for f in frames], [folder / f"{f:05d}.png" for f in frames])
