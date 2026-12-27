"""Simulated events drawn by the shots: a 6 keV photon in a gas pixel detector, electron by electron.

Emission direction: the validated Sauter sampler of xpol_art (oxygen K shell).
Electron transport: Joy's single-scattering Monte Carlo (screened Rutherford elastic scattering,
Joy-Luo energy loss) in dimethyl ether (DME).
Gas and readout values: Tables 1 and 2 of the IXPE detector paper, arXiv:2107.05496.
Lengths are millimetres in the visible laboratory frame, with the photon along -z.

    python -m visualization.events               # self-check
    python -m visualization.events events.npz    # everything the shots draw
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from xpol_art import (OXYGEN_K_BINDING_KEV, photoelectron_kinetic_energy, rotate_local_to_lab,  # noqa: E402
                      sample_sauter_k, sauter_density)
from visualization.story import EVPA_DEG  # noqa: E402

PHOTON_KEV, EVPA = 6.0, math.radians(EVPA_DEG)
W_KEV = 0.028                                            # mean energy per freed electron
AUGER_KEV = 0.50                                         # oxygen KLL
DENSITY = 0.8e5 * 46.07e-3 / (8.314 * 293.15) * 1e-3     # g/cm3: ideal gas, 800 mbar, 20 C
#            Z  A       atoms  mean excitation energy [keV]
ELEMENTS = ((6, 12.011, 2, 0.069), (1, 1.008, 6, 0.019), (8, 15.999, 1, 0.092))
MOLAR = sum(a * n for _, a, n, _ in ELEMENTS)
GAP, PITCH, DIFFUSION = 10.0, 0.050, 0.068               # mm, mm, mm per sqrt(cm)
CUTOFF_KEV = 0.05


def transport(direction, energy, rng):
    """Follow electrons from the origin; return freed-electron positions and owners."""
    d = np.array(direction, float)
    n = len(d)
    p, e, spent = np.zeros((n, 3)), np.full(n, float(energy)), np.zeros(n)
    alive, dots, owner = np.arange(n), [], []
    while alive.size:
        E = e[alive]
        rate = []                                        # inverse mean free path per element [1/cm]
        for z, _, atoms, _ in ELEMENTS:
            a = 3.4e-3 * z**0.67 / E
            sigma = 5.21e-21 * z**2 / E**2 * 4 * np.pi / (a * (1 + a)) * ((E + 511) / (E + 1024)) ** 2
            rate.append(sigma * atoms * DENSITY * 6.022e23 / MOLAR)
        rate = np.array(rate)
        total = rate.sum(0)
        step = -np.log(rng.random(alive.size)) / total
        loss = sum(78500 * DENSITY * (z * atoms / MOLAR) / E * np.log(1.166 * (E + 0.85 * j) / j)
                   for z, _, atoms, j in ELEMENTS)
        used = np.minimum(loss * step, E)
        step = used / loss
        new = p[alive] + d[alive] * (10 * step)[:, None]
        # one dot every W_KEV of deposited energy
        before = spent[alive]
        k0, k1 = np.floor(before / W_KEV).astype(int), np.floor((before + used) / W_KEV).astype(int)
        for i in np.flatnonzero(k1 > k0):
            f = ((np.arange(k0[i], k1[i]) + 1) * W_KEV - before[i]) / used[i]
            dots.append(p[alive[i]] + f[:, None] * (new[i] - p[alive[i]]))
            owner.append(np.full(len(f), alive[i]))
        p[alive], e[alive], spent[alive] = new, E - used, before + used
        # scatter on an element chosen by its rate
        pick = (rng.random(alive.size) * total > np.cumsum(rate, 0)).sum(0).clip(0, 2)
        a = 3.4e-3 * np.array([z for z, *_ in ELEMENTS])[pick] ** 0.67 / E
        u = rng.random(alive.size)
        c = 1 - 2 * a * u / (1 + a - u)
        s, phi = np.sqrt(np.maximum(0, 1 - c * c)), rng.uniform(0, 2 * np.pi, alive.size)
        t = d[alive]
        helper = np.where(np.abs(t[:, 2:]) < 0.9, [[0, 0, 1.0]], [[1.0, 0, 0]])
        e1 = np.cross(t, helper)
        e1 /= np.linalg.norm(e1, axis=1, keepdims=True)
        e2 = np.cross(t, e1)
        d[alive] = c[:, None] * t + (s * np.cos(phi))[:, None] * e1 + (s * np.sin(phi))[:, None] * e2
        alive = alive[e[alive] > CUTOFF_KEV]
    dots, owner = np.concatenate(dots), np.concatenate(owner)
    order = np.argsort(owner, kind="stable")             # keeps time order inside a track
    return dots[order], owner[order]


def pixel(xy):
    """Centre of the hexagonal pixel that holds each point."""
    q = (xy[:, 0] * math.sqrt(3) / 3 - xy[:, 1] / 3) / (PITCH / math.sqrt(3))
    r = (2 / 3 * xy[:, 1]) / (PITCH / math.sqrt(3))
    cube = np.stack([q, -q - r, r], 1)
    near = np.round(cube)
    worst, rows = np.abs(near - cube).argmax(1), np.arange(len(xy))
    near[rows, worst] = 0
    near[rows, worst] = -near.sum(1)
    q, r = near[:, 0], near[:, 2]
    return np.stack([PITCH * (q + r / 2), PITCH * math.sqrt(3) / 2 * r], 1)


def readout(dots, height, rng):
    """Drift, diffuse, amplify and bin one event: arrival points, pixel centres, charges."""
    drift = np.maximum(height + dots[:, 2], 0) / 10
    hits = dots[:, :2] + rng.normal(size=(len(dots), 2)) * (DIFFUSION * np.sqrt(drift))[:, None]
    centres, index = np.unique(pixel(hits).round(6), axis=0, return_inverse=True)
    return hits, centres, np.bincount(index.ravel(), rng.exponential(size=len(dots)))


def reconstruct(xy, q):
    """Two-pass moments analysis: whole-track axis, faint end, then the start only."""
    def axis(points, weight, about):
        d = points - about
        return 0.5 * math.atan2(2 * (weight * d[:, 0] * d[:, 1]).sum(),
                                (weight * (d[:, 0] ** 2 - d[:, 1] ** 2)).sum())
    mean = (q[:, None] * xy).sum(0) / q.sum()
    phi = axis(xy, q, mean)
    u = np.array([math.cos(phi), math.sin(phi)])
    along = (xy - mean) @ u
    width = math.sqrt((q * along**2).sum() / q.sum())
    if (q * along**3).sum() < 0:                          # the long faint tail is the start
        u, along = -u, -along
    head = along > 0.6 * width
    if head.sum() < 3:
        return phi, mean + u * width
    start = (q[head, None] * xy[head]).sum(0) / q[head].sum()
    weight = q * np.exp(-np.linalg.norm(xy - start, axis=1) / PITCH)
    return axis(xy, weight, start), start


def to_lab(local):
    return rotate_local_to_lab(local, np.array((0, 0, -1.0)), np.array((1.0, 0, 0)))


def emission(n, seed, photon_kev=PHOTON_KEV, evpa=EVPA):
    """Photon-frame photoelectron directions of n fully polarized photons."""
    return sample_sauter_k(photoelectron_kinetic_energy(photon_kev, OXYGEN_K_BINDING_KEV),
                           polarization=1.0, evpa_rad=evpa, size=n, rng=np.random.default_rng(seed))


def tracks(directions, rng):
    """Photoelectron and Auger-electron charge of every photon."""
    n = len(directions)
    photo, owner = transport(directions, photoelectron_kinetic_energy(PHOTON_KEV, OXYGEN_K_BINDING_KEV), rng)
    v = rng.normal(size=(n, 3))
    auger, who = transport(v / np.linalg.norm(v, axis=1, keepdims=True), AUGER_KEV, rng)
    return (np.split(photo, np.searchsorted(owner, np.arange(1, n))),
            np.split(auger, np.searchsorted(who, np.arange(1, n))))


def many(n, seed):
    """n unselected photons at random heights: tracks and (pixels, charges, lab angle, start) for each."""
    rng = np.random.default_rng(seed)
    photo, auger = tracks(to_lab(emission(n, seed)), rng)
    seen = []
    for t, a in zip(photo, auger):
        _, xy, q = readout(np.concatenate([t, a]), rng.uniform(1, GAP), rng)
        seen.append((xy, q, *reconstruct(xy, q)))
    return photo, auger, seen


def modulation(phi):
    """Amplitude and angle of the 180-degree modulation of a set of azimuths."""
    z = 2 * np.mean(np.exp(2j * np.asarray(phi)))
    return abs(z), np.angle(z) / 2


def self_check(n=3000):
    photo, auger, seen = many(n, seed=5)
    first, last = [], []
    for t in photo:
        path = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(t, axis=0), axis=1))])
        first.append((path < path[-1] / 4).mean())
        last.append((path > path[-1] * 3 / 4).mean())
    freed = np.mean([len(t) for t in photo])
    extent = np.mean([np.linalg.norm(t - t[0], axis=1).max() for t in photo])
    mu, psi = modulation([-s[2] for s in seen])           # the lab y axis is minus the photon-frame y axis
    print(f"freed electrons {freed:.0f} + {np.mean([len(a) for a in auger]):.0f} Auger; extent {extent:.2f} mm; "
          f"charge in first / last quarter of the path {np.mean(first):.2f} / {np.mean(last):.2f}; "
          f"modulation at P=100% {mu:.2f}, angle {math.degrees(psi):.1f} deg (true {EVPA_DEG})")
    assert abs(freed * W_KEV - 5.4569) < 0.1              # energy is conserved
    assert np.mean(last) > 1.3 * np.mean(first)           # a track ends brighter than it starts
    assert abs(math.degrees(psi) - EVPA_DEG) < 4 * math.degrees(1 / (mu * math.sqrt(2 * n)))
    assert 0.4 < mu < 0.7


def legible_event(height=1.0):
    """One event of typical length, near-horizontal and well reconstructed: chosen because it is easy to read."""
    for seed, direction in enumerate(to_lab(emission(1000, 3))):
        rng = np.random.default_rng(seed)
        photo, auger = (group[0] for group in tracks(direction[None], rng))
        hits, xy, q = readout(np.concatenate([photo, auger]), height, rng)
        phi, start = reconstruct(xy, q)
        true = math.atan2(direction[1], direction[0])
        error, off_axis = ((x + np.pi / 2) % np.pi - np.pi / 2 for x in (phi - true, true + EVPA))
        if (np.linalg.norm(photo - photo[0], axis=1).max() > 0.42 and abs(direction[2]) < 0.35
                and abs(math.degrees(error)) < 8 and 8 < abs(math.degrees(off_axis)) < 25):
            return dict(photo=photo, auger=auger, hits=hits, pixels=xy, charge=q, phi=phi, start=start, height=height)
    raise RuntimeError("no event meets the legibility cuts")


def probability_cloud(n, photon_kev, evpa, seed=1):
    """n electrons filling the volume r^3 = W / W_max(6 keV) uniformly, so dense means likely at every energy."""
    local = emission(n, seed, photon_kev, evpa)
    kinetic = photoelectron_kinetic_energy(photon_kev, OXYGEN_K_BINDING_KEV)
    w = sauter_density(local[:, 2].clip(-1, 1), np.arctan2(local[:, 1], local[:, 0]), kinetic, 1.0, evpa)
    slow = photoelectron_kinetic_energy(PHOTON_KEV, OXYGEN_K_BINDING_KEV)
    mu = np.linspace(-1, 1, 4001)
    peak = sauter_density(mu, np.zeros_like(mu), slow, 1.0, 0.0).max()
    radius = np.cbrt(w / peak * np.random.default_rng(seed + 1).random(n))
    return to_lab(local), radius


def export(path, drawn=44, clouds=24):
    _, _, seen = many(2400, seed=11)
    size = max(len(s[1]) for s in seen[:drawn])
    pad = np.full((drawn, size, 3), np.nan)
    for row, (xy, q, *_) in zip(pad, seen):
        row[:len(q)] = np.column_stack([xy, q])
    energies = np.geomspace(6.0, 50.0, clouds)
    sweep = [probability_cloud(9000, e, 0.0) for e in energies]
    one = legible_event()
    direction, radius = probability_cloud(16000, PHOTON_KEV, EVPA)
    angles = np.array([s[2] for s in seen])
    print("2400 photons: modulation %.3f, lab angle %.1f deg" % (modulation(angles)[0], math.degrees(modulation(angles)[1])))
    np.savez_compressed(
        path, evpa=-EVPA, angles=angles, drawn_pixels=pad.astype(np.float32),
        drawn_phi=angles[:drawn], drawn_start=np.array([s[3] for s in seen[:drawn]]),
        cloud=(direction * radius[:, None]).astype(np.float32), energies=energies,
        sweep_direction=np.float32([d for d, _ in sweep]), sweep_radius=np.float32([r for _, r in sweep]),
        **{f"one_{k}": v for k, v in one.items()})


if __name__ == "__main__":
    export(sys.argv[1]) if len(sys.argv) > 1 else self_check()
