"""Shared DFT Fourier epicycles math used by both live Manim worker and code generator."""

from __future__ import annotations

import numpy as np

FOURIER_SHAPES: tuple[str, ...] = ("heart", "star", "infinity", "clover")


def sample_shape_complex(shape: str = "heart", n_samples: int = 180) -> np.ndarray:
    """Return complex 2D curve samples for a named parametric shape."""
    ts = np.linspace(0.0, 2.0 * np.pi, max(32, int(n_samples)), endpoint=False)
    key = (shape or "heart").strip().lower()

    if key == "star":
        r = 1.65 + 0.72 * np.cos(5.0 * ts)
        xs = r * np.cos(ts)
        ys = r * np.sin(ts)
        return xs + 1j * ys

    if key == "infinity":
        denom = 1.0 + np.sin(ts) ** 2
        xs = 2.65 * np.cos(ts) / denom
        ys = 2.65 * np.sin(ts) * np.cos(ts) / denom
        return xs + 1j * ys

    if key == "clover":
        r = 2.25 * np.cos(3.0 * ts)
        xs = r * np.cos(ts)
        ys = r * np.sin(ts)
        return xs + 1j * ys

    # Default: iconic smooth parametric heart
    xs = 16.0 * np.sin(ts) ** 3
    ys = 13.0 * np.cos(ts) - 5.0 * np.cos(2.0 * ts) - 2.0 * np.cos(3.0 * ts) - np.cos(4.0 * ts)
    return xs + 1j * ys


def compute_fourier_components(
    shape: str = "heart",
    harmonics: int = 15,
    radius_scale: float = 0.145,
    n_samples: int = 180,
) -> tuple[list[tuple[int, complex, float]], np.ndarray]:
    """Compute top-N DFT epicycle components sorted by amplitude descending.

    Returns (components, dense_curve_pts_xy) where each component is (freq, coeff, amp).
    """
    raw = sample_shape_complex(shape, n_samples=n_samples)
    key = (shape or "heart").strip().lower()
    if key == "heart":
        z = raw * float(radius_scale) - 0.15j
    else:
        z = raw * (float(radius_scale) / 0.145)

    n = len(z)
    fft_vals = np.fft.fft(z) / n
    freqs = np.fft.fftfreq(n, d=1.0 / n)

    components = sorted(
        [(int(round(f)), complex(c), float(abs(c))) for f, c in zip(freqs, fft_vals) if abs(c) > 0.008],
        key=lambda item: item[2],
        reverse=True,
    )[: max(1, int(harmonics))]

    dense_ts = np.linspace(0.0, 2.0 * np.pi, 180, endpoint=True)
    dense_pts = eval_epicycle_curve(components, dense_ts)
    return components, dense_pts


def eval_epicycle_tip(
    components: list[tuple[int, complex, float]],
    phase_rad: float,
) -> tuple[float, float]:
    """Return local (x, y) tip position at phase_rad."""
    val = sum(coeff * np.exp(1j * freq * phase_rad) for freq, coeff, _amp in components)
    return float(val.real), float(val.imag)


def eval_epicycle_curve(
    components: list[tuple[int, complex, float]],
    phases: np.ndarray,
) -> np.ndarray:
    """Vectorized evaluation returning shape (len(phases), 3) local points."""
    z = np.zeros(len(phases), dtype=complex)
    for freq, coeff, _amp in components:
        z += coeff * np.exp(1j * freq * phases)
    return np.column_stack([z.real, z.imag, np.zeros(len(phases), dtype=float)])
