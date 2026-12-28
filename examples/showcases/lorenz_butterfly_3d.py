"""3D Lorenz Strange Attractor with 3 diverging chaotic trajectories."""

from manim import *
import numpy as np


def _integrate_lorenz(p0: tuple[float, float, float], steps: int = 1600, dt: float = 0.008) -> np.ndarray:
    sigma, rho, beta = 10.0, 28.0, 8.0 / 3.0

    def deriv(state: np.ndarray) -> np.ndarray:
        x, y, z = state
        return np.array([
            sigma * (y - x),
            x * (rho - z) - y,
            x * y - beta * z,
        ])

    pts = np.zeros((steps, 3), dtype=float)
    s = np.array(p0, dtype=float)
    for i in range(steps):
        pts[i] = s
        k1 = deriv(s)
        k2 = deriv(s + 0.5 * dt * k1)
        k3 = deriv(s + 0.5 * dt * k2)
        k4 = deriv(s + dt * k3)
        s = s + (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)

    # Center vertically and scale neatly to fit 3D camera frame
    pts[:, 2] -= 25.0
    pts *= 0.14
    return pts


class LorenzButterfly3D(ThreeDScene):
    def construct(self):
        self.camera.background_color = "#070b14"

        title = Text("Lorenz Strange Attractor (3D)", font_size=32, color="#f8fafc").to_corner(UL, buff=0.4)
        subtitle = Text("3 Trajectories Starting Δx₀ = 0.02 Apart", font_size=17, color="#94a3b8")
        subtitle.next_to(title, DOWN, aligned_edge=LEFT, buff=0.1)
        self.add_fixed_in_frame_mobjects(title, subtitle)

        axes = ThreeDAxes(
            x_range=[-3.5, 3.5, 1],
            y_range=[-3.5, 3.5, 1],
            z_range=[-3.5, 3.5, 1],
            x_length=6.5,
            y_length=6.5,
            z_length=5.5,
            axis_config={"color": "#334155", "stroke_width": 1.6},
        )

        self.set_camera_orientation(phi=68 * DEGREES, theta=-45 * DEGREES, zoom=0.95)
        self.play(Write(title), FadeIn(subtitle), Create(axes), run_time=1.0)

        specs = [
            ((0.10, 0.0, 0.0), "#38bdf8"),
            ((0.12, 0.0, 0.0), "#f472b6"),
            ((0.08, 0.0, 0.0), "#facc15"),
        ]
        curves = []
        for p0, color in specs:
            pts = _integrate_lorenz(p0, steps=1350, dt=0.0085)[::3]
            curve = VMobject(stroke_color=color, stroke_width=2.6, stroke_opacity=0.9)
            curve.set_points_smoothly(pts)
            curves.append(curve)

        self.begin_ambient_camera_rotation(rate=0.26)
        self.play(*[Create(c) for c in curves], run_time=6.2, rate_func=linear)
        self.wait(1.3)
        self.stop_ambient_camera_rotation()
