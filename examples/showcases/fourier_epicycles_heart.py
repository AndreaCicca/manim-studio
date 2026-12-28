"""Fourier Epicycles drawing a heart curve using real DFT coefficients."""

from manim import *
import numpy as np


class FourierEpicyclesHeart(Scene):
    def construct(self):
        self.camera.background_color = "#090d18"

        title = Text("Fourier Epicycles", font_size=36, color="#f8fafc").to_corner(UL, buff=0.5)
        subtitle = Text("15 Rotating Phasors Reconstructing a Heart Curve", font_size=18, color="#94a3b8")
        subtitle.next_to(title, DOWN, aligned_edge=LEFT, buff=0.14)
        self.play(Write(title), FadeIn(subtitle, shift=RIGHT * 0.2), run_time=1.0)

        # Sample parametric heart curve and compute its Discrete Fourier Transform
        n_samples = 180
        ts = np.linspace(0, 2 * np.pi, n_samples, endpoint=False)
        xs = 16.0 * np.sin(ts) ** 3
        ys = 13.0 * np.cos(ts) - 5.0 * np.cos(2 * ts) - 2.0 * np.cos(3 * ts) - np.cos(4 * ts)
        z = (xs + 1j * ys) * 0.145 - 0.15j

        fft_vals = np.fft.fft(z) / n_samples
        freqs = np.fft.fftfreq(n_samples, d=1.0 / n_samples)

        components = sorted(
            [(int(round(f)), complex(c), abs(c)) for f, c in zip(freqs, fft_vals) if abs(c) > 0.01],
            key=lambda item: item[2],
            reverse=True,
        )[:15]

        phase = ValueTracker(0.0)
        origin = np.array([0.0, -0.35, 0.0])

        def epicycle_tip(t_val: float) -> np.ndarray:
            pos = origin.copy()
            for freq, coeff, _amp in components:
                val = coeff * np.exp(1j * freq * t_val)
                pos = pos + np.array([val.real, val.imag, 0.0])
            return pos

        def build_epicycles() -> VGroup:
            t_val = phase.get_value()
            group = VGroup()
            pos = origin.copy()
            for idx, (freq, coeff, amp) in enumerate(components):
                val = coeff * np.exp(1j * freq * t_val)
                nxt = pos + np.array([val.real, val.imag, 0.0])
                circ_color = "#38bdf8" if idx % 2 == 0 else "#818cf8"
                circ = Circle(radius=amp, stroke_color=circ_color, stroke_width=1.4, stroke_opacity=0.48)
                circ.move_to(pos)
                vec = Line(pos, nxt, color="#e2e8f0", stroke_width=1.8, stroke_opacity=0.88)
                group.add(circ, vec)
                pos = nxt
            dot = Dot(pos, radius=0.075, color="#fb7185")
            glow = Dot(pos, radius=0.18, color="#f43f5e", fill_opacity=0.28)
            group.add(glow, dot)
            return group

        epicycles = always_redraw(build_epicycles)
        tip_proxy = always_redraw(lambda: Dot(epicycle_tip(phase.get_value()), radius=0.001, fill_opacity=0.0))

        # Background faint reference trace
        ref_pts = [epicycle_tip(t) for t in np.linspace(0, 2 * np.pi, 180)]
        ref_curve = VMobject(stroke_color="#1e293b", stroke_width=2.0)
        ref_curve.set_points_smoothly(ref_pts)

        # Glowing TracedPath drawn live by the final phasor tip
        trace = TracedPath(
            tip_proxy.get_center,
            stroke_color="#f472b6",
            stroke_width=4.6,
            dissipating_time=None,
        )

        # Live readout badge
        readout = always_redraw(
            lambda: Text(
                f"t = {phase.get_value() / (2 * np.pi) * 100:5.1f}%   |   Harmonics: {len(components)}",
                font_size=18,
                color="#7dd3fc",
            ).to_corner(DR, buff=0.45)
        )

        self.add(ref_curve, tip_proxy, trace, epicycles, readout)
        self.play(phase.animate.set_value(2 * np.pi), run_time=6.5, rate_func=linear)
        self.play(FadeOut(epicycles, run_time=0.8))
        self.play(trace.animate.set_stroke(color="#fb7185", width=6.2), run_time=0.6)
        self.wait(0.8)
