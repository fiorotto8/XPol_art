# Differential cross sections for photoelectric and Compton X-ray polarimetry

## Scope

This document is a physics and implementation guide for generating the **initial emission directions and energies of electrons produced by 1–100 keV X-rays**, with emphasis on photoelectric polarimetry in gas detectors for space instrumentation.

> **Implementation status of this repository.** The rendered visual set and
> `src/xpol_art/` currently implement the normalized leading-order Sauter
> K-shell angular kernel for oxygen K-shell photoabsorption, with a separately
> declared illustrative detector response. The evaluated total/subshell rates,
> alternative atomic models, molecular-edge data, and Compton process discussed
> below are requirements and extension guidance; they are not claimed as
> implemented by the present artwork workflow.

The package described here should separate three layers that are often mixed in simplified polarimetry simulations:

1. **Interaction probability:** total and subshell cross sections determine whether the photon undergoes photoelectric absorption, Compton scattering, or Rayleigh scattering, and which element and shell are involved.
2. **Primary final state:** a differential cross section generates the photoelectron or Compton recoil direction and energy.
3. **Detector response:** electron transport, multiple scattering, ionization, diffusion, amplification, readout, containment, and reconstruction convert the initial direction into an observed modulation.

The first two layers can be implemented in a small standalone package. The third should normally be delegated to Geant4, PENELOPE, Garfield++, or a validated detector-specific model.

The central recommendation is:

> Use evaluated **total and subshell cross-section data** for rates and shell selection. Use a normalized angular kernel only for the direction. Do not use the familiar \(Z^5 E^{-7/2}\) formula as a production cross-section database.

A sensible model hierarchy is:

| Model | Intended use | Main limitation |
|---|---|---|
| Non-relativistic dipole | Unit tests, conceptual plots, very low photoelectron energy | No relativistic forward focusing; shell structure reduced to an asymmetry parameter |
| Normalized Sauter K-shell kernel | Default compact analytic model for light elements and K/L1 emission | Leading order in \(\alpha Z\); not a general subshell or near-edge solution |
| Gavrila / relativistic partial-wave DCS | Precision atomic simulation | More complex; requires tabulation or a dedicated backend such as PHOTACS |
| Molecular photoionization data | Precision close to molecular edges and resonances | Molecule- and energy-specific; no universal atomic replacement |

Compton scattering should be included as an optional process throughout 1–100 keV. Its relative rate is material dependent, but it becomes progressively more important as the photoelectric cross section falls, especially in low-\(Z\) gases toward the upper end of the range.

---

## 1. Coordinate and polarization conventions

Ambiguous angle conventions are the most common source of sign and \(90^\circ\) errors.

Let the incident photon propagate along the unit vector

\[
\hat{\boldsymbol{k}}=\hat{\boldsymbol{z}}.
\]

Choose a transverse reference axis \(\hat{\boldsymbol{e}}_1=\hat{\boldsymbol{x}}\). For a beam whose electric-vector position angle, EVPA, is zero, \(\hat{\boldsymbol{e}}_1\) is the electric-field direction. Complete a right-handed frame with

\[
\hat{\boldsymbol{e}}_2
= \hat{\boldsymbol{k}}\times\hat{\boldsymbol{e}}_1
= \hat{\boldsymbol{y}}.
\]

The emitted-electron direction is

\[
\hat{\boldsymbol{n}}_e =
\sin\theta\cos\phi\,\hat{\boldsymbol{e}}_1
+\sin\theta\sin\phi\,\hat{\boldsymbol{e}}_2
+\cos\theta\,\hat{\boldsymbol{k}},
\]

with

\[
\mu\equiv\cos\theta,\qquad
d\Omega=d\mu\,d\phi.
\]

Use normalized linear Stokes parameters

\[
q=\frac{Q}{I},\qquad
u=\frac{U}{I},
\]

and define

\[
P_{\rm L}=\sqrt{q^2+u^2},\qquad
\psi=\frac{1}{2}\operatorname{atan2}(u,q).
\]

Physical inputs require \(0\le P_{\rm L}\le1\). The combination that enters the cross section is

\[
q\cos2\phi+u\sin2\phi
=P_{\rm L}\cos 2(\phi-\psi).
\]

For the convention above:

- **photoelectric emission is maximal parallel to the EVPA**;
- **Compton scattering is maximal perpendicular to the EVPA**.

Some polarimetry papers define the incident photon along \(-z\). Their forward-focusing denominator is then written \(1+\beta\cos\theta\), rather than \(1-\beta\cos\theta\). The physics is identical after reversing the polar axis.

Circular polarization \(V\) does not enter the ordinary spin-unresolved electron-direction distribution of an unpolarized, randomly oriented target at the level needed for standard X-ray linear polarimetry. Keep \(V\) in an interface only if spin polarization or more specialized atomic observables will be modeled.

---

## 2. Factor the cross section into rate and angular shape

For element \(j\) and subshell \(s\), write

\[
\frac{d\sigma_{js}}{d\Omega}
=
\sigma_{js}(E_\gamma)\,
W_{js}(\theta,\phi;E_\gamma,q,u),
\]

where

\[
\int_{4\pi} W_{js}\,d\Omega=1.
\]

This factorization is valuable because the integrated shell cross section \(\sigma_{js}\) can come from an evaluated library, while the normalized direction kernel \(W_{js}\) can be replaced independently.

For a fixed bound shell in the independent-atom approximation,

\[
\frac{d^2\sigma_{js}}{dT_e\,d\Omega}
=
\frac{d\sigma_{js}}{d\Omega}\,
\delta\!\left[T_e-\left(E_\gamma-B_{js}\right)\right],
\]

so that

\[
T_e \simeq E_\gamma-B_{js}.
\]

Here \(B_{js}\) is the shell binding energy. A more exact energy balance is

\[
E_\gamma =
T_e + E_{\rm recoil} + E_{\rm relax},
\]

where \(E_{\rm relax}\) is released through fluorescence, Auger emission, and possibly more complicated shake-up or shake-off channels. In ordinary detector Monte Carlo, \(E_{\rm recoil}\) is neglected and \(E_{\rm relax}\) is represented by an atomic-relaxation cascade.

The delta function is broadened by the natural shell width, the incident-energy spread, molecular or solid-state effects, and the detector resolution. Close to an absorption edge, a single sharp atomic shell energy is not the most precise description.

### Material and shell selection

For a material containing elements with number densities \(n_j\), the linear photoelectric attenuation coefficient is

\[
\mu_{\rm pe}(E_\gamma)
=
\sum_j n_j \sum_s \sigma_{js}(E_\gamma).
\]

Conditioned on a photoelectric interaction, select the element with

\[
P(j\mid{\rm pe},E_\gamma)
=
\frac{n_j\sigma_j(E_\gamma)}
{\sum_i n_i\sigma_i(E_\gamma)},
\]

and then select the shell with

\[
P(s\mid j,{\rm pe},E_\gamma)
=
\frac{\sigma_{js}(E_\gamma)}
{\sum_r\sigma_{jr}(E_\gamma)}.
\]

Only shells satisfying \(E_\gamma>B_{js}\) are accessible.

For a path length \(L\),

\[
P_{\rm int}=1-\exp[-\mu_{\rm tot}(E_\gamma)L].
\]

If full photon transport is simulated,

\[
\mu_{\rm tot}
=
\mu_{\rm pe}+\mu_{\rm C}+\mu_{\rm R},
\]

where \(\mu_{\rm C}\) and \(\mu_{\rm R}\) are incoherent Compton and coherent Rayleigh terms. Pair production is absent below its 1.022 MeV threshold.

Use **number density**, not mass fraction, in element-selection probabilities. A mass attenuation coefficient in \(\mathrm{cm^2\,g^{-1}}\) must first be combined with the density, or converted consistently to a per-atom cross section.

---

## 3. General angular structure

For an unpolarized and randomly oriented target, with electron spin unobserved, the linearly polarized differential cross section can be represented in the photon frame as

\[
W_s(\mu,\phi)
=
\frac{p_s(\mu)}{2\pi}
\left[
1+a_s(\mu)
\left(q\cos2\phi+u\sin2\phi\right)
\right],
\]

where

\[
\int_{-1}^{1}p_s(\mu)\,d\mu=1.
\]

The function \(p_s(\mu)\) is the polar-angle marginal, while \(a_s(\mu)\) is the local polarization analyzing power. This form is particularly useful for Monte Carlo:

1. sample \(\mu\) from \(p_s(\mu)\);
2. sample \(\phi\) conditionally from
   \[
   p(\phi\mid\mu)
   =
   \frac{1}{2\pi}
   \left[1+P_{\rm L}a_s(\mu)\cos2(\phi-\psi)\right].
   \]

A relativistic partial-wave calculation supplies \(p_s\) and \(a_s\). The simple dipole and Sauter models below are analytic special cases.

---

## 4. Non-relativistic dipole photoionization

### 4.1 General subshell asymmetry parameter

Within the electric-dipole approximation, a common shell-resolved form is

\[
\boxed{
\frac{d\sigma_s}{d\Omega}
=
\frac{\sigma_s}{4\pi}
\left[
1-\frac{\beta_{2,s}}{2}P_2(\cos\theta)
+\frac{3\beta_{2,s}}{4}\sin^2\theta
\left(q\cos2\phi+u\sin2\phi\right)
\right]
}
\]

with

\[
P_2(x)=\frac{1}{2}(3x^2-1).
\]

The symbol \(\beta_{2,s}\) is the **photoelectron angular-asymmetry parameter**. It must not be confused with the electron speed \(\beta_v=v/c\).

For a general subshell, \(\beta_{2,s}\) is energy dependent and is determined by the allowed dipole channels and their relative phases. A fixed value of two is justified for an ideal \(s\)-shell dipole transition, not for every shell.

### 4.2 K-shell or other ideal \(s\)-shell limit

For \(\beta_{2,s}=2\),

\[
\frac{d\sigma_s}{d\Omega}
=
\frac{3\sigma_s}{8\pi}\sin^2\theta
\left[
1+P_{\rm L}\cos2(\phi-\psi)
\right].
\]

For a fully polarized beam,

\[
\boxed{
\frac{d\sigma_s}{d\Omega}
=
\frac{3\sigma_s}{4\pi}
\sin^2\theta\cos^2(\phi-\psi)
}
\]

and for an unpolarized beam,

\[
\frac{d\sigma_s}{d\Omega}
=
\frac{3\sigma_s}{8\pi}\sin^2\theta.
\]

After integrating over \(\theta\),

\[
p(\phi)
=
\frac{1}{2\pi}
\left[
1+P_{\rm L}\cos2(\phi-\psi)
\right].
\]

Thus, for an ideal dipole generator,

\[
\left\langle\cos2(\phi-\psi)\right\rangle
=
\frac{P_{\rm L}}{2}.
\]

This is a useful unit test. It is not the detector modulation factor: track scattering and reconstruction reduce the observed modulation.

---

## 5. Relativistic forward focusing

The photoelectron Lorentz factors are obtained from its kinetic energy, not directly from the incident photon energy:

\[
\gamma=1+\frac{T_e}{m_ec^2},
\qquad
\beta_v=\sqrt{1-\gamma^{-2}},
\]

with

\[
m_ec^2=510.99895069\ {\rm keV}.
\]

Representative values are:

| \(T_e\) (keV) | \(\beta_v\) |
|---:|---:|
| 1 | 0.06247 |
| 5 | 0.13887 |
| 10 | 0.19499 |
| 30 | 0.32838 |
| 50 | 0.41269 |
| 100 | 0.54822 |

Even below 100 keV, the polar distribution is visibly shifted toward the incident-photon direction.

### 5.1 Compact normalized relativistic-dipole kernel

A widely used compact shape is

\[
\boxed{
W_{\rm rd}(\mu,\phi)
=
\frac{3(1-\beta_v^2)^2}{8\pi}
\frac{1-\mu^2}{(1-\beta_v\mu)^4}
\left[
1+P_{\rm L}\cos2(\phi-\psi)
\right]
}
\]

and is exactly normalized over \(4\pi\). Its polar marginal is

\[
p_{\rm rd}(\mu)
=
\frac{3}{4}(1-\beta_v^2)^2
\frac{1-\mu^2}{(1-\beta_v\mu)^4}.
\]

This model preserves an exactly sinusoidal, unit-analyzing-power azimuthal distribution while introducing the dominant relativistic forward focusing. It is a good visualization and regression-test model.

It is not the complete relativistic K-shell cross section. In particular, it omits terms that give a small nonzero probability perpendicular to the EVPA, Coulomb corrections in \(\alpha Z\), and the shell dependence of the atomic wave functions.

---

## 6. Normalized Sauter K-shell angular kernel

A more complete analytic K-shell shape, still at leading order in \(\alpha Z\), can be written in normalized form. Define

\[
\chi=1-\beta_v\mu
\]

and

\[
\mathcal N(\gamma)
=
1+
\frac{3}{4}
\frac{\gamma(\gamma-2)}{\gamma+1}
\left[
1-
\frac{1}{2\beta_v\gamma^2}
\ln\left(\frac{1+\beta_v}{1-\beta_v}\right)
\right].
\]

For a fully linearly polarized photon with EVPA \(\psi\),

\[
\boxed{
\begin{aligned}
W_1(\mu,\phi)
={}&
\frac{3}{4\pi\gamma^4\mathcal N}
\frac{1-\mu^2}{\chi^4}
\\
&\times
\left\{
\cos^2(\phi-\psi)
\left[
1-\frac{1}{2}\gamma(\gamma-1)\chi
\right]
+
\frac{1}{4}\gamma(\gamma-1)^2\chi
\right\}.
\end{aligned}
}
\]

For an unpolarized photon,

\[
\boxed{
W_0(\mu)
=
\frac{3}{8\pi\gamma^4\mathcal N}
\frac{1-\mu^2}{\chi^4}
\left[
1+
\frac{1}{2}\gamma(\gamma-1)(\gamma-2)\chi
\right].
}
\]

Both expressions integrate to one. For a partially polarized beam,

\[
W(\mu,\phi)
=
(1-P_{\rm L})W_0(\mu)
+
P_{\rm L}W_1(\mu,\phi;\psi).
\]

The limit \(T_e\rightarrow0\) is the non-relativistic dipole law.

### 6.1 Efficient conditional sampler

Define

\[
H(\mu)
=
1-\frac{1}{2}\gamma(\gamma-1)\chi,
\qquad
C(\mu)
=
\frac{1}{4}\gamma(\gamma-1)^2\chi.
\]

The Sauter distribution can then be sampled without a two-dimensional grid:

\[
p(\mu)=2\pi W_0(\mu),
\]

followed by

\[
p(\phi\mid\mu)
=
\frac{1}{2\pi}
\left[
1+P_{\rm L}A_{\rm S}(\mu)\cos2(\phi-\psi)
\right],
\]

where

\[
\boxed{
A_{\rm S}(\mu)=\frac{H(\mu)}{H(\mu)+2C(\mu)}.
}
\]

The distribution is non-factorized because \(A_{\rm S}\) depends on \(\mu\), but conditional sampling remains simple.

The intrinsic azimuthal analyzing power after integrating over \(\mu\) is

\[
\overline A_{\rm S}(T_e)
=
\int_{-1}^{1}p(\mu)A_{\rm S}(\mu)\,d\mu.
\]

For this leading-order kernel it remains close to unity in the range of interest:

| \(T_e\) (keV) | \(\overline A_{\rm S}\) |
|---:|---:|
| 5 | 0.99995 |
| 10 | 0.99981 |
| 30 | 0.99829 |
| 50 | 0.99528 |
| 100 | 0.98158 |

These values are **intrinsic cross-section values**, not realistic detector modulation factors.

### 6.2 Validity

The Sauter–Gavrila derivation is fundamentally a K-shell result. The implementation documented by Geant4 quotes the conditions

\[
\alpha Z\ll1,
\qquad
0.1<\beta_v<0.99.
\]

The K-shell and L1-shell distributions have the same angular shape up to a constant in the unscreened Coulomb approximation. L2, L3, and outer-shell distributions are not generally identical.

For light gas elements such as C, O, F, and Ne, the small-\(\alpha Z\) condition is favorable, and K-shell absorption often dominates once sufficiently above the K edge. The approximation becomes less controlled:

- very close to threshold;
- below the quoted \(\beta_v\) range;
- for high-\(Z\) gases such as Xe;
- when L, M, or outer shells contribute materially;
- when molecular resonances or anisotropies are relevant.

Do not silently apply the K-shell Sauter kernel to every shell in a precision package. Make that behavior an explicit model option.

---

## 7. Full relativistic atomic treatment

The most precise practical atomic calculation is a relativistic partial-wave treatment. For a randomly oriented target, the angular distribution can be expressed schematically as

\[
\frac{d\sigma_s}{d\Omega}
=
C_s
\left[
\sum_L A_{sL}P_L(\mu)
-
\left(q\cos2\phi+u\sin2\phi\right)
\sum_L B_{sL}P_L^{(2)}(\mu)
\right],
\]

where the coefficients are constructed from relativistic bound-to-continuum matrix elements. Odd and even \(L\) terms can describe forward-backward asymmetry and higher-order angular structure; the \(\phi\) dependence retains the linear-polarization harmonic required by symmetry.

The PHOTACS program of Sabbatucci and Salvat solves the Dirac equation in a Dirac–Hartree–Fock–Slater potential and calculates:

- subshell photoionization and excitation cross sections;
- absorption-edge structure and level-width effects;
- photoelectron angular distributions;
- arbitrary linear-polarization states specified through Stokes parameters.

For a package whose stated purpose is “most precise possible,” the correct architecture is therefore to support a table backend:

```text
energy -> shell integrated cross section
energy, mu -> unpolarized polar marginal
energy, mu -> linear-polarization analyzing power
```

Interpolation then produces \(p_s(\mu)\) and \(a_s(\mu)\) for the generic conditional sampler in Section 3.

The full Gavrila K-shell expression includes first-order Coulomb corrections proportional to \(\pi\alpha Z/\beta_v\). Its explicit \(F(\theta,\phi)\) and \(G(\theta,\phi)\) functions are long and easy to transcribe incorrectly. A compact package should either:

1. bind or tabulate a verified implementation; or
2. validate a transcription point-by-point against the Geant4 polarized Livermore model and the published Gavrila result.

The normalized Sauter kernel above is preferable to an untested transcription that only appears more exact.

---

## 8. Energy dependence of the photoelectric cross section

### 8.1 The useful scaling law

In the non-relativistic K-shell asymptotic approximation, the polarized differential cross section is often written in the form

\[
\frac{d\sigma_K}{d\Omega}
\propto
\alpha^4 r_e^2 Z^5
\left(\frac{m_ec^2}{E_\gamma}\right)^{7/2}
\frac{\sin^2\theta\cos^2(\phi-\psi)}
{(1-\beta_v\cos\theta)^4}.
\]

In the strict \(\beta_v\rightarrow0\) limit, integration gives the familiar scaling

\[
\sigma_K
\approx
\frac{16\sqrt{2}\pi}{3}
\alpha^4 r_e^2 Z^5
\left(\frac{m_ec^2}{E_\gamma}\right)^{7/2}.
\]

This explains the rapid fall with energy and strong increase with atomic number. It is not a reliable numerical cross section across 1–100 keV because:

- the exponent is not universal for the total atomic cross section;
- different shells open at discrete thresholds;
- the cross section is discontinuous at absorption edges;
- screening, relativistic effects, and atomic structure modify the normalization and slope;
- near-edge resonances are absent;
- a compound or molecule is not represented by one effective \(Z\).

A power law is acceptable for a hand estimate or schematic plot. It should not decide process, element, or shell probabilities in Monte Carlo.

### 8.2 Recommended data sources

**NIST XCOM** supplies total photoelectric, coherent, incoherent, and total attenuation data for elements, compounds, and mixtures over 1 keV–100 GeV. Its photoelectric data are based principally on Scofield's relativistic central-potential calculations. XCOM is useful for total rates and cross-checks, but it is not an angular-distribution library.

**EPDL97 / EPICS2017** provide evaluated total and subshell photoelectric data, binding energies, scattering functions, and other quantities suited to photon-transport Monte Carlo.

**xraylib** provides a convenient C/Python interface for total and shell-resolved cross sections, edge energies, level widths, fluorescence and Auger quantities, scattering functions, Compton profiles, and polarized differential scattering functions.

Relevant xraylib conventions are:

```python
# cm^2 / g
xraylib.CS_Photo(Z, E_keV)
xraylib.CS_Photo_Total(Z, E_keV)
xraylib.CS_Photo_Partial(Z, shell, E_keV)

# barn / atom
xraylib.CSb_Photo(Z, E_keV)
xraylib.CSb_Photo_Total(Z, E_keV)
xraylib.CSb_Photo_Partial(Z, shell, E_keV)

xraylib.EdgeEnergy(Z, shell)       # keV
xraylib.AtomicLevelWidth(Z, shell) # keV
```

The `Photo_Total` and `Photo_Partial` family uses the internally consistent Kissel shell treatment. Do not combine shell probabilities from one cross-section family with a total from another without checking that the shell sum and total agree to the intended precision.

**PHOTACS** is the stronger choice when detailed near-edge shell cross sections and angular distributions are required.

**Geant4 Livermore or PENELOPE** should be used as transport benchmarks. They also supply atomic relaxation and electron transport, which a direction-only package does not.

### 8.3 Interpolation rules

Cross-section interpolation is part of the physics model.

- Never interpolate through an absorption edge.
- Split every shell table at its threshold.
- Use log-log interpolation for a smooth positive cross section away from edges.
- Retain explicit points immediately below and above each edge.
- Interpolate shell cross sections independently; sum only after interpolation.
- Use linear interpolation for signed or zero-crossing angular coefficients unless a better representation is defined.
- Test the interpolation by integrating the differential table back to the shell cross section.
- Record the data-library version and checksum in generated output.

XCOM itself treats total photoelectric interpolation above the K edge differently from the shell-resolved region below it. A custom package should be at least as explicit.

### 8.4 Molecules and gas mixtures

The independent-atom mixture rule is

\[
\sigma_{\rm mol}(E)
\simeq
\sum_j N_j\sigma_j(E),
\]

where \(N_j\) is the number of atoms of element \(j\) in the molecule. This is the standard transport approximation.

For gases such as DME or CF\(_4\), it is normally adequate for broad interaction probabilities sufficiently above the constituent edges. It is not exact close to an edge: chemical shifts, near-edge resonances, molecular orbitals, and orientation-dependent matrix elements can alter both the energetic and angular distributions. At 1 keV, for example, a light-element K edge may still be close enough that molecular data deserve examination if percent-level precision is claimed.

A clean software design should therefore distinguish:

```text
AtomicMixtureBackend
MolecularCrossSectionBackend
```

rather than hiding all compounds behind an “effective element.”

---

## 9. Reference photoelectric sampler in NumPy

The following code samples the normalized leading-order Sauter K-shell distribution. It uses a one-dimensional numerical inverse CDF for \(\mu\) and an exact rejection step for the conditional azimuth.

```python
from __future__ import annotations

import math
from typing import Tuple

import numpy as np
from numpy.typing import NDArray

ME_C2_KEV = 510.99895069
TWO_PI = 2.0 * math.pi


def _linear_polarization(q: float, u: float) -> Tuple[float, float]:
    """Return (linear polarization fraction, EVPA in radians)."""
    p = math.hypot(q, u)
    if p > 1.0 + 1.0e-12:
        raise ValueError(f"Unphysical normalized Stokes vector: q^2+u^2={p*p}")
    p = min(p, 1.0)
    psi = 0.5 * math.atan2(u, q) if p > 0.0 else 0.0
    return p, psi


def _atanh_over_x(x: NDArray[np.float64]) -> NDArray[np.float64]:
    """Stable atanh(x)/x for |x| < 1."""
    x = np.asarray(x, dtype=float)
    out = np.empty_like(x)
    small = np.abs(x) < 1.0e-5
    x2 = x[small] * x[small]
    out[small] = 1.0 + x2 / 3.0 + x2 * x2 / 5.0
    out[~small] = np.arctanh(x[~small]) / x[~small]
    return out


def sauter_unpolarized_pdf(
    mu: NDArray[np.float64] | float,
    kinetic_energy_keV: float,
) -> NDArray[np.float64]:
    """
    Normalized Sauter K-shell PDF per unit solid angle for an
    unpolarized photon. The result integrates to one over dmu dphi.
    """
    if kinetic_energy_keV < 0.0:
        raise ValueError("Photoelectron kinetic energy must be non-negative")

    mu = np.asarray(mu, dtype=float)
    if np.any((mu < -1.0) | (mu > 1.0)):
        raise ValueError("mu must lie in [-1, 1]")

    gamma = 1.0 + kinetic_energy_keV / ME_C2_KEV
    beta = math.sqrt(max(0.0, 1.0 - gamma**-2))
    chi = 1.0 - beta * mu

    ratio = float(_atanh_over_x(np.array([beta]))[0]) / gamma**2
    norm = (
        1.0
        + 0.75
        * gamma
        * (gamma - 2.0)
        / (gamma + 1.0)
        * (1.0 - ratio)
    )

    correction = (
        1.0
        + 0.5
        * gamma
        * (gamma - 1.0)
        * (gamma - 2.0)
        * chi
    )

    return (
        3.0
        / (8.0 * math.pi * gamma**4 * norm)
        * (1.0 - mu * mu)
        / chi**4
        * correction
    )


def sauter_local_analyzing_power(
    mu: NDArray[np.float64] | float,
    kinetic_energy_keV: float,
) -> NDArray[np.float64]:
    """A_S(mu) entering p(phi|mu)."""
    mu = np.asarray(mu, dtype=float)
    gamma = 1.0 + kinetic_energy_keV / ME_C2_KEV
    beta = math.sqrt(max(0.0, 1.0 - gamma**-2))
    chi = 1.0 - beta * mu

    h = 1.0 - 0.5 * gamma * (gamma - 1.0) * chi
    c = 0.25 * gamma * (gamma - 1.0) ** 2 * chi
    analyzing = h / (h + 2.0 * c)

    if np.any(np.abs(analyzing) > 1.0 + 1.0e-10):
        raise RuntimeError("Sauter analyzing power left its physical range")
    return np.clip(analyzing, -1.0, 1.0)


def _sample_cos2_azimuth(
    amplitude: NDArray[np.float64],
    psi: float,
    rng: np.random.Generator,
) -> NDArray[np.float64]:
    """
    Sample p(phi) = [1 + amplitude*cos(2*(phi-psi))] / (2*pi).
    Each event may have a different amplitude.
    """
    amplitude = np.asarray(amplitude, dtype=float)
    if np.any(np.abs(amplitude) > 1.0 + 1.0e-12):
        raise ValueError("Azimuthal amplitude must lie in [-1, 1]")

    phi = np.empty(amplitude.size, dtype=float)
    pending = np.arange(amplitude.size)

    while pending.size:
        candidate = rng.uniform(0.0, TWO_PI, size=pending.size)
        a = amplitude[pending]
        envelope = 1.0 + np.abs(a)
        accept_probability = (
            1.0 + a * np.cos(2.0 * (candidate - psi))
        ) / envelope
        accepted = rng.random(pending.size) < accept_probability
        phi[pending[accepted]] = candidate[accepted]
        pending = pending[~accepted]

    return phi


def sample_sauter_k(
    kinetic_energy_keV: float,
    q: float,
    u: float,
    size: int,
    rng: np.random.Generator | None = None,
    cdf_grid_size: int = 32769,
) -> NDArray[np.float64]:
    """
    Return local directions with photon along +z and Stokes reference along +x.

    Output shape: (size, 3).
    """
    if size < 0:
        raise ValueError("size must be non-negative")
    if cdf_grid_size < 1025:
        raise ValueError("Use at least 1025 CDF points")

    rng = np.random.default_rng() if rng is None else rng
    p_linear, psi = _linear_polarization(q, u)

    mu_grid = np.linspace(-1.0, 1.0, cdf_grid_size)
    p_mu = TWO_PI * sauter_unpolarized_pdf(
        mu_grid, kinetic_energy_keV
    )

    dmu = np.diff(mu_grid)
    cell_area = 0.5 * (p_mu[:-1] + p_mu[1:]) * dmu
    cdf = np.concatenate(([0.0], np.cumsum(cell_area)))
    if not np.isfinite(cdf[-1]) or cdf[-1] <= 0.0:
        raise RuntimeError("Failed to construct Sauter CDF")
    cdf /= cdf[-1]

    mu = np.interp(rng.random(size), cdf, mu_grid)
    local_a = (
        p_linear
        * sauter_local_analyzing_power(mu, kinetic_energy_keV)
    )
    phi = _sample_cos2_azimuth(local_a, psi, rng)

    sin_theta = np.sqrt(np.maximum(0.0, 1.0 - mu * mu))
    return np.column_stack(
        (
            sin_theta * np.cos(phi),
            sin_theta * np.sin(phi),
            mu,
        )
    )


def rotate_local_to_lab(
    directions_local: NDArray[np.float64],
    photon_direction: NDArray[np.float64],
    transverse_reference: NDArray[np.float64],
) -> NDArray[np.float64]:
    """
    Rotate local directions into the laboratory frame.

    transverse_reference defines psi=0 after projection perpendicular
    to the photon direction.
    """
    directions_local = np.asarray(directions_local, dtype=float)
    k = np.asarray(photon_direction, dtype=float)
    ref = np.asarray(transverse_reference, dtype=float)

    k_norm = np.linalg.norm(k)
    if not np.isfinite(k_norm) or k_norm == 0.0:
        raise ValueError("photon_direction must be finite and non-zero")
    k = k / k_norm

    e1 = ref - np.dot(ref, k) * k
    e1_norm = np.linalg.norm(e1)

    if e1_norm < 1.0e-12:
        basis = np.eye(3)
        fallback = basis[np.argmin(np.abs(basis @ k))]
        e1 = fallback - np.dot(fallback, k) * k
        e1_norm = np.linalg.norm(e1)

    e1 /= e1_norm
    e2 = np.cross(k, e1)

    return (
        directions_local[:, [0]] * e1
        + directions_local[:, [1]] * e2
        + directions_local[:, [2]] * k
    )
```

For repeated energies, cache the \(\mu\) CDF. For a continuous spectrum, precompute CDFs on an energy grid and either select the nearest validated grid point or interpolate the underlying PDF before rebuilding a CDF. Do not interpolate CDF ordinates blindly across an absorption edge.

---

## 10. Compton scattering

### 10.1 Why it belongs in the package

Photoelectric polarimetry usually dominates the soft-X-ray design logic, but a 1–100 keV interaction package should include Compton scattering because:

- its relative contribution grows with energy as photoelectric absorption falls;
- low-\(Z\) gases can retain a substantial incoherent-scattering component at tens of keV;
- a Compton event has the opposite azimuthal phase relative to a photoelectric event;
- misclassified Compton events can therefore alter a reconstructed modulation;
- Compton polarimetry is itself a primary technique in the hard-X-ray band.

The exact photoelectric/Compton crossover must be calculated for the actual composition, pressure or density, path length, thresholds, and event selection.

### 10.2 Free-electron Klein–Nishina differential cross section

Let

\[
\kappa=\frac{E_\gamma}{m_ec^2},
\qquad
\epsilon=\frac{E_\gamma'}{E_\gamma}
=
\frac{1}
{1+\kappa(1-\cos\theta)}.
\]

Here \(\theta\) and \(\phi\) describe the **scattered photon**. For a linearly polarized incident photon,

\[
\boxed{
\frac{d\sigma_{\rm KN}}{d\Omega}
=
\frac{r_e^2}{2}\epsilon^2
\left[
\epsilon+\epsilon^{-1}
-\sin^2\theta
-P_{\rm L}\sin^2\theta
\cos2(\phi-\psi)
\right].
}
\]

For \(P_{\rm L}=1\), this is equivalent to

\[
\frac{d\sigma_{\rm KN}}{d\Omega}
=
\frac{r_e^2}{2}\epsilon^2
\left[
\epsilon+\epsilon^{-1}
-2\sin^2\theta\cos^2(\phi-\psi)
\right].
\]

The maximum is at \(\phi-\psi=\pi/2\): the scattering plane is preferentially perpendicular to the electric field.

At fixed \(\theta\), define the Compton analyzing power

\[
A_{\rm KN}(\theta,E_\gamma)
=
\frac{\sin^2\theta}
{\epsilon+\epsilon^{-1}-\sin^2\theta}.
\]

Then

\[
p(\phi\mid\theta)
=
\frac{1}{2\pi}
\left[
1-P_{\rm L}A_{\rm KN}
\cos2(\phi-\psi)
\right].
\]

The total free-electron cross section is

\[
\begin{aligned}
\sigma_{\rm KN}
=2\pi r_e^2
\Bigg\{&
\frac{1+\kappa}{\kappa^3}
\left[
\frac{2\kappa(1+\kappa)}{1+2\kappa}
-\ln(1+2\kappa)
\right]
\\
&+
\frac{\ln(1+2\kappa)}{2\kappa}
-\frac{1+3\kappa}{(1+2\kappa)^2}
\Bigg\}.
\end{aligned}
\]

At very small \(\kappa\), evaluate this with a stable series or a trusted library to avoid cancellation.

### 10.3 Energy and recoil-electron direction

The recoil-electron kinetic energy is

\[
T_e=E_\gamma-E_\gamma'
=E_\gamma(1-\epsilon).
\]

The maximum energy transfer occurs for backscatter:

\[
T_{e,\max}
=
\frac{2E_\gamma^2}{m_ec^2+2E_\gamma}.
\]

The scattered-photon angle can be written as a function of \(T_e\):

\[
\cos\theta
=
1-
\frac{m_ec^2\,T_e}
{E_\gamma(E_\gamma-T_e)}.
\]

Therefore,

\[
\boxed{
\frac{d^2\sigma}{dT_e\,d\phi}
=
\frac{d\sigma}{d\Omega}
\frac{m_ec^2}{(E_\gamma-T_e)^2}.
}
\]

For a free electron initially at rest, momentum conservation gives

\[
\boldsymbol{p}_e
=
\boldsymbol{p}_\gamma-\boldsymbol{p}_\gamma'.
\]

In the local photon frame,

\[
\boldsymbol{p}_e c
=
\left(
-E_\gamma'\sin\theta\cos\phi,\,
-E_\gamma'\sin\theta\sin\phi,\,
E_\gamma-E_\gamma'\cos\theta
\right).
\]

Hence

\[
\phi_e=\phi+\pi\pmod{2\pi},
\]

and

\[
\cos\theta_e
=
\frac{E_\gamma-E_\gamma'\cos\theta}
{\sqrt{T_e(T_e+2m_ec^2)}}.
\]

Because linear polarimetry is invariant under \(\phi\rightarrow\phi+\pi\), the recoil-electron azimuth carries the same second-harmonic phase as the scattering plane. Sampling the scattered photon and then applying momentum conservation is safer than deriving and implementing a separate recoil-electron angular Jacobian.

### 10.4 Bound-electron corrections

The free-electron Klein–Nishina result is not fully adequate at the low end of 1–100 keV. Atomic binding introduces:

- suppression through an incoherent scattering function \(S(q,Z)\);
- shell thresholds and vacancy production;
- Doppler broadening from the initial electron momentum distribution;
- non-coplanar recoil when the bound electron has transverse momentum;
- atomic relaxation after the vacancy is created.

A common low-energy model uses

\[
\frac{d\sigma_{\rm incoh}}{d\Omega}
\simeq
\frac{d\sigma_{\rm KN}}{d\Omega}S(q,Z).
\]

The momentum-transfer convention is library specific. With xraylib, use `MomentTransf(E, theta)` to generate the argument expected by `SF_Compt`; do not insert an independently defined \(q\) without checking units.

For Doppler broadening, use shell-resolved Compton profiles. xraylib provides `ComptonProfile` and `ComptonProfile_Partial`. A fully three-dimensional relativistic impulse-approximation model is preferable when recoil-electron direction is itself an observable. Geant4's Monash low-energy Compton model was designed to avoid the forced coplanarity of simpler bound-electron implementations.

---

## 11. Reference free-electron Compton sampler

```python
def sample_compton_free(
    photon_energy_keV: float,
    q: float,
    u: float,
    size: int,
    rng: np.random.Generator | None = None,
    cdf_grid_size: int = 32769,
) -> dict[str, NDArray[np.float64]]:
    """
    Sample polarized free-electron Compton scattering.

    Local frame:
      incident photon: +z
      q > 0 reference: +x

    Returns scattered-photon and recoil-electron directions and energies.
    """
    if photon_energy_keV <= 0.0:
        raise ValueError("photon_energy_keV must be positive")
    if size < 0:
        raise ValueError("size must be non-negative")

    rng = np.random.default_rng() if rng is None else rng
    p_linear, psi = _linear_polarization(q, u)

    kappa = photon_energy_keV / ME_C2_KEV
    mu_grid = np.linspace(-1.0, 1.0, cdf_grid_size)
    sin2_grid = 1.0 - mu_grid * mu_grid
    eps_grid = 1.0 / (1.0 + kappa * (1.0 - mu_grid))

    # Constants cancel when constructing the normalized marginal.
    p_mu = eps_grid**2 * (
        eps_grid + 1.0 / eps_grid - sin2_grid
    )

    dmu = np.diff(mu_grid)
    area = 0.5 * (p_mu[:-1] + p_mu[1:]) * dmu
    cdf = np.concatenate(([0.0], np.cumsum(area)))
    cdf /= cdf[-1]

    mu = np.interp(rng.random(size), cdf, mu_grid)
    sin2 = np.maximum(0.0, 1.0 - mu * mu)
    epsilon = 1.0 / (1.0 + kappa * (1.0 - mu))

    analyzing = sin2 / (
        epsilon + 1.0 / epsilon - sin2
    )

    # Minus sign: Compton maximum is perpendicular to the EVPA.
    phi = _sample_cos2_azimuth(
        -p_linear * analyzing, psi, rng
    )

    sin_theta = np.sqrt(sin2)
    scattered_direction = np.column_stack(
        (
            sin_theta * np.cos(phi),
            sin_theta * np.sin(phi),
            mu,
        )
    )

    scattered_energy = photon_energy_keV * epsilon
    electron_energy = photon_energy_keV - scattered_energy

    electron_momentum_ec = np.column_stack(
        (
            -scattered_energy * sin_theta * np.cos(phi),
            -scattered_energy * sin_theta * np.sin(phi),
            photon_energy_keV - scattered_energy * mu,
        )
    )
    norm = np.linalg.norm(electron_momentum_ec, axis=1)
    electron_direction = electron_momentum_ec / norm[:, None]

    return {
        "scattered_photon_energy_keV": scattered_energy,
        "recoil_electron_energy_keV": electron_energy,
        "scattered_photon_direction_local": scattered_direction,
        "recoil_electron_direction_local": electron_direction,
        "theta_scattered_photon_rad": np.arccos(mu),
        "phi_scattering_plane_rad": phi,
    }
```

The free-electron model is appropriate for validating signs, normalization, energy conservation, and ideal modulation. It is not a substitute for an incoherent-scattering-function and Compton-profile treatment when low-energy bound-electron effects matter.

---

## 12. Event-generation sequence

A clean photon interaction generator should execute the following sequence.

### 12.1 Transport and process choice

At the current photon energy and material:

\[
w_{\rm pe}=\mu_{\rm pe},\qquad
w_{\rm C}=\mu_{\rm C},\qquad
w_{\rm R}=\mu_{\rm R}.
\]

Sample a free path from

\[
\ell=-\frac{\ln U}{\mu_{\rm tot}}
\]

and then select the process in proportion to its \(w\).

### 12.2 Photoelectric event

1. Select element \(j\) from \(n_j\sigma_j\).
2. Select shell \(s\) from \(\sigma_{js}\).
3. Set \(T_e=E_\gamma-B_{js}\), with optional recoil and level-width corrections.
4. Select the shell-specific angular backend:
   - dipole;
   - Sauter K/L1;
   - tabulated partial-wave;
   - molecular.
5. Sample \((\theta,\phi)\) in the photon frame.
6. Rotate the direction into the instrument frame.
7. Generate the atomic-relaxation cascade if energy deposition is needed.

### 12.3 Compton event

1. Select an element according to the incoherent cross section.
2. Sample bound or free-electron Compton kinematics.
3. Generate the scattered photon and recoil electron.
4. Continue transporting the scattered photon.
5. Generate shell relaxation if the selected atomic model creates a vacancy.

### 12.4 Output record

A useful event record is:

```text
process
incident_energy_keV
incident_direction_lab
q, u
element_Z
shell
binding_energy_keV
electron_kinetic_energy_keV
electron_direction_local
electron_direction_lab
scattered_photon_energy_keV
scattered_photon_direction_lab
theta
phi
cross_section_backend
angular_model
data_version
event_weight
```

Store the local angles as well as the laboratory vector. This makes convention errors diagnosable.

---

## 13. Space-polarimetry geometry

### 13.1 Off-axis photons

Always sample in the photon-local frame and then rotate to the detector frame. Sampling \(\phi\) directly in the readout plane is correct only for normal incidence.

For an inclined beam, projection of the three-dimensional emission direction changes the reconstructed two-dimensional angle. Even an unpolarized beam can acquire geometric structure after projection and event selection. Off-axis photoelectric polarimeters can therefore develop terms beyond a pure detector-plane \(\cos2\phi\) curve.

The reference polarization axis must be projected perpendicular to each photon direction:

\[
\boldsymbol{e}_{1,\perp}
=
\boldsymbol{e}_{\rm ref}
-
(\boldsymbol{e}_{\rm ref}\cdot\hat{\boldsymbol{k}})
\hat{\boldsymbol{k}}.
\]

Normalize this vector and construct \(\boldsymbol{e}_2=\hat{\boldsymbol{k}}\times\boldsymbol{e}_1\). The `rotate_local_to_lab` function above implements this operation with a degeneracy fallback.

### 13.2 Spacecraft roll and Stokes rotation

If the transverse basis is rotated by an angle \(\chi\), normalized Stokes parameters rotate through twice that angle. For a passive rotation of the reference axes,

\[
\begin{pmatrix}
q'\\u'
\end{pmatrix}
=
\begin{pmatrix}
\cos2\chi & \sin2\chi\\
-\sin2\chi & \cos2\chi
\end{pmatrix}
\begin{pmatrix}
q\\u
\end{pmatrix}.
\]

Choose active or passive conventions once and test them with a beam polarized along a known detector axis. Do not infer the sign from a plot after the fact.

### 13.3 Physical direction versus reconstructed direction

The differential cross section defines the initial continuum-electron momentum at the absorption site. A gas detector observes the subsequent ionization trail. The reconstructed angle is affected by:

- elastic multiple scattering;
- inelastic collisions and secondary electrons;
- the Bragg peak;
- Auger-electron charge near the conversion point;
- fluorescent-photon escape or reabsorption;
- diffusion during drift;
- GEM or Micromegas amplification;
- readout pitch, noise, thresholds, and saturation;
- truncation or escape of long tracks;
- the reconstruction algorithm.

The detector response is commonly summarized by an energy-dependent modulation factor \(\mu_{100}(E)\):

\[
p_{\rm rec}(\phi\mid E)
=
\frac{1}{2\pi}
\left[
1+\mu_{100}(E)P_{\rm L}
\cos2(\phi-\psi)
\right].
\]

This equation describes the reconstructed observable. It must not be substituted for the microscopic differential cross section when simulating electron directions.

---

## 14. Quantitative and artistic visualization

For a three-dimensional “emission cloud,” plot the sampled unit vectors on a sphere together with:

- the incident-photon axis;
- the EVPA axis;
- the transverse plane;
- optional color or marker encoding of electron kinetic energy.

For quantitative density maps, bin uniformly in \(\mu=\cos\theta\) and \(\phi\), not uniformly in \(\theta\). Equal increments of \(\mu\) and \(\phi\) correspond to equal solid angle. A histogram in \(\theta\) includes the Jacobian \(\sin\theta\) and can be visually misleading.

```python
import matplotlib.pyplot as plt


def plot_direction_cloud(
    directions: NDArray[np.float64],
    title: str,
) -> None:
    fig = plt.figure(figsize=(9, 7))
    ax = fig.add_subplot(projection="3d")

    ax.scatter(
        directions[:, 0],
        directions[:, 1],
        directions[:, 2],
        s=2,
        alpha=0.25,
    )

    ax.quiver(0, 0, 0, 0, 0, 1, length=1.2)
    ax.quiver(0, 0, 0, 1, 0, 0, length=1.2)

    ax.set_xlabel("e1 / EVPA reference")
    ax.set_ylabel("e2")
    ax.set_zlabel("incident photon")
    ax.set_title(title)
    ax.set_box_aspect((1, 1, 1))
    plt.show()


def plot_azimuth(directions: NDArray[np.float64]) -> None:
    phi = np.arctan2(directions[:, 1], directions[:, 0])
    plt.figure(figsize=(8, 5))
    plt.hist(phi, bins=72, density=True)
    plt.xlabel("photoelectron azimuth [rad]")
    plt.ylabel("probability density")
    plt.show()
```

For publication-quality angular maps, a Mollweide or equal-area spherical projection is more informative than a perspective scatter cloud. The three-dimensional cloud remains useful for communicating the relation between the photon axis, EVPA, and forward focusing.

---

## 15. Suggested package structure

```text
xpol_dcs/
├── pyproject.toml
├── README.md
├── src/xpol_dcs/
│   ├── __init__.py
│   ├── constants.py
│   ├── stokes.py
│   ├── frames.py
│   ├── materials.py
│   ├── cross_sections.py
│   ├── photoelectric.py
│   ├── compton.py
│   ├── relaxation.py
│   ├── sampling.py
│   ├── visualize.py
│   └── cli.py
└── tests/
    ├── test_normalization.py
    ├── test_stokes_rotation.py
    ├── test_photoelectric_limits.py
    ├── test_compton_kinematics.py
    ├── test_edges.py
    ├── test_material_weights.py
    └── test_against_geant4.py
```

The public API should keep cross-section and angular models independent:

```python
class PhotoelectricCrossSectionBackend:
    def total(self, Z: int, energy_keV: float) -> float: ...
    def partial(self, Z: int, shell: int, energy_keV: float) -> float: ...
    def binding_energy(self, Z: int, shell: int) -> float: ...


class PhotoelectronAngularBackend:
    def sample(
        self,
        Z: int,
        shell: int,
        photon_energy_keV: float,
        q: float,
        u: float,
        size: int,
        rng: np.random.Generator,
    ) -> NDArray[np.float64]: ...
```

This prevents an analytic direction model from accidentally replacing evaluated rate data.

Recommended command-line examples are:

```bash
xpol-dcs photoelectric \
  --element F \
  --energy-keV 6 \
  --polarization 1.0 \
  --evpa-deg 30 \
  --model sauter \
  --events 100000 \
  --plot sphere

xpol-dcs compton \
  --element C \
  --energy-keV 80 \
  --polarization 1.0 \
  --evpa-deg 0 \
  --model bound \
  --events 100000 \
  --plot mollweide
```

---

## 16. Validation requirements

A direction generator should not be accepted because its plot “looks right.” At minimum, automate the following tests.

### Normalization

Verify numerically that

\[
\int_{-1}^{1}\int_0^{2\pi}W(\mu,\phi)\,d\phi\,d\mu=1
\]

for unpolarized, partially polarized, and fully polarized inputs at all test energies.

### Photoelectric limits

- \(T_e\rightarrow0\): Sauter must approach the dipole law.
- \(P_{\rm L}=0\): the azimuth must be uniform.
- \(P_{\rm L}=1\): the dipole model must vanish perpendicular to the EVPA.
- The photoelectric maximum must be parallel to the EVPA.
- For the ideal dipole model,
  \[
  2\langle\cos2(\phi-\psi)\rangle=P_{\rm L}.
  \]

### Stokes and frame rotations

Rotate the EVPA by \(\Delta\psi\) and verify that the angular distribution rotates by the same physical angle while \(q,u\) rotate by \(2\Delta\psi\). Test arbitrary photon directions, including directions nearly parallel to the nominal reference axis.

### Energetics

For photoelectric events,

\[
T_e+B_s=E_\gamma
\]

within the selected approximation.

For free Compton events,

\[
E_\gamma'= \frac{E_\gamma}
{1+(E_\gamma/m_ec^2)(1-\cos\theta)},
\]

and

\[
E_\gamma=E_\gamma'+T_e.
\]

Verify momentum conservation vectorially.

### Compton polarization sign

At \(\theta=90^\circ\), a fully polarized beam must scatter preferentially at \(\phi-\psi=90^\circ\), not at zero. This test catches the most common phase error.

### Cross-section consistency

- The sum of accessible shell cross sections should reproduce the selected backend's total photoelectric cross section within its documented convention.
- No interpolation may bridge an edge.
- Compound totals should reproduce the independent-atom mixture rule.
- `cm2/g` and `barn/atom` APIs should agree after unit conversion.

### External comparison

Generate direction histograms for representative elements and energies and compare with:

- Geant4 `G4LivermorePolarizedPhotoElectricModel`;
- Geant4 polarized Compton models;
- PHOTACS angular tables where available.

A useful validation matrix is C, O, F, Ne, Ar, and Xe, evaluated just above important edges and at 2, 6, 10, 30, 50, and 100 keV where kinematically allowed.

---

## 17. Recommended implementation for 1–100 keV

For a first usable package:

1. Use xraylib or an EPDL/EPICS table for process, element, and shell probabilities.
2. Use the normalized Sauter kernel for K and explicitly labeled L1 events in light elements.
3. Use a dipole model with a tabulated \(\beta_{2,s}(E)\), or a PHOTACS table, for other shells.
4. Include the free polarized Klein–Nishina sampler and expose a bound-electron backend.
5. Generate atomic relaxation only when deposited energy or track topology is needed.
6. Keep detector transport outside the cross-section package.
7. Validate all signs and normalizations against Geant4.

For a precision release:

- ingest PHOTACS shell-resolved angular tables;
- add explicit near-edge and molecular backends;
- use scattering functions and Compton profiles;
- propagate data-library versions and uncertainties;
- compare generated distributions with calibration data, not only another Monte Carlo.

The most defensible default for a visualizer is therefore:

```text
rates:      evaluated shell cross sections
energy:     E_gamma - binding energy
direction:  normalized Sauter for supported K/L1 shells
fallback:   dipole or tabulated partial-wave DCS
Compton:    polarized Klein-Nishina + optional bound corrections
```

---

## References

1. F. Sauter, “Über den atomaren Photoeffekt in der K-Schale nach der relativistischen Wellenmechanik Diracs,” *Annalen der Physik* **403** (1931). [doi:10.1002/andp.19314030406](https://doi.org/10.1002/andp.19314030406)

2. F. Sauter, “Über den atomaren Photoeffekt bei großer Härte der anregenden Strahlung,” *Annalen der Physik* **401** (1931). [doi:10.1002/andp.19314010205](https://doi.org/10.1002/andp.19314010205)

3. M. Gavrila, “Relativistic K-Shell Photoeffect,” *Physical Review* **113**, 514–526 (1959). [doi:10.1103/PhysRev.113.514](https://doi.org/10.1103/PhysRev.113.514)

4. M. Gavrila, “Relativistic L-Shell Photoeffect,” *Physical Review* **124**, 1132–1141 (1961). [doi:10.1103/PhysRev.124.1132](https://doi.org/10.1103/PhysRev.124.1132)

5. U. Fano, K. W. McVoy, and J. R. Albers, “Sauter Theory of the Photoelectric Effect,” *Physical Review* **116**, 1147 (1959). [doi:10.1103/PhysRev.116.1147](https://doi.org/10.1103/PhysRev.116.1147)

6. R. H. Pratt, A. Ron, and H. K. Tseng, “Atomic Photoelectric Effect Above 10 keV,” *Reviews of Modern Physics* **45**, 273 (1973). [doi:10.1103/RevModPhys.45.273](https://doi.org/10.1103/RevModPhys.45.273)

7. L. Sabbatucci and F. Salvat, “Theory and calculation of the atomic photoeffect,” *Radiation Physics and Chemistry* **121**, 122–140 (2016). [doi:10.1016/j.radphyschem.2015.10.021](https://doi.org/10.1016/j.radphyschem.2015.10.021)

8. J. H. Scofield, *Theoretical Photoionization Cross Sections from 1 to 1500 keV*, UCRL-51326 (1973). [OSTI record](https://www.osti.gov/biblio/4545040)

9. D. E. Cullen, J. H. Hubbell, and L. Kissel, *EPDL97: The Evaluated Photon Data Library, ’97 Version*, UCRL-50400, Vol. 6, Rev. 5 (1997).

10. M. J. Berger et al., [NIST XCOM: Photon Cross Sections Database](https://www.nist.gov/pml/xcom-photon-cross-sections-database).

11. G. O. Depaola and F. Longo, “Measuring polarization in the X-ray range: New simulation method for deriving photoelectron angular distributions,” *Nuclear Instruments and Methods in Physics Research A* **566**, 590–597 (2006). [doi:10.1016/j.nima.2006.07.060](https://doi.org/10.1016/j.nima.2006.07.060)

12. F. Muleri et al., “The Gas Pixel Detector as an X-ray photoelectric polarimeter with a large field of view,” *Proceedings of SPIE* **7011** (2008). [doi:10.1117/12.789621](https://doi.org/10.1117/12.789621), [arXiv:0810.2693](https://arxiv.org/abs/0810.2693)

13. O. Klein and Y. Nishina, “Über die Streuung von Strahlung durch freie Elektronen nach der neuen relativistischen Quantendynamik von Dirac,” *Zeitschrift für Physik* **52**, 853–868 (1929). [doi:10.1007/BF01366453](https://doi.org/10.1007/BF01366453)

14. A. Brunetti et al., “A library for X-ray–matter interaction cross sections for X-ray fluorescence applications,” *Spectrochimica Acta Part B* **59**, 1725–1731 (2004). [doi:10.1016/j.sab.2004.03.014](https://doi.org/10.1016/j.sab.2004.03.014)

15. T. Schoonjans et al., “The xraylib library for X-ray–matter interactions. Recent developments,” *Spectrochimica Acta Part B* **66**, 776–784 (2011). [doi:10.1016/j.sab.2011.09.011](https://doi.org/10.1016/j.sab.2011.09.011)

16. [xraylib source and API](https://github.com/tschoonj/xraylib).

17. [Geant4 Physics Reference Manual: Photoelectric Effect](https://geant4.web.cern.ch/documentation/dev/prm_html/PhysicsReferenceManual/electromagnetic/gamma_incident/photoelectric/photoelec.html).

18. [Geant4 Physics Reference Manual: Polarized Livermore Photoelectric Model](https://geant4.web.cern.ch/documentation/dev/prm_html/PhysicsReferenceManual/electromagnetic/gamma_incident/photoelectric/livermore_photoelectric.html).

19. [Geant4 Physics Reference Manual: Polarized Livermore Compton Model](https://geant4.web.cern.ch/documentation/dev/prm_html/PhysicsReferenceManual/electromagnetic/polarized_incident/livermore_polarizedcompton.html).

20. [Geant4 Physics Reference Manual: Monash Low-Energy Compton Model](https://geant4.web.cern.ch/documentation/dev/prm_html/PhysicsReferenceManual/electromagnetic/gamma_incident/compton/monash_compton.html).
