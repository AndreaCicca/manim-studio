"""Classic 3B1B-style Unit Circle projecting live sin(theta) and cos(theta) waves."""

from manim import *
import numpy as np


class UnitCircleSineWave(Scene):
    def construct(self):
        self.camera.background_color = "#090d18"

        title = Text("Unit Circle → Sine Wave", font_size=34, color="#f8fafc").to_corner(UL, buff=0.45)
        self.play(Write(title), run_time=0.8)

        theta = ValueTracker(0.0)
        center = np.array([-3.9, -0.35, 0.0])
        radius = 1.65

        # Unit circle frame on the left
        circle = Circle(radius=radius, color="#475569", stroke_width=2.6).move_to(center)
        h_axis = Line(center + LEFT * 2.15, center + RIGHT * 2.15, color="#334155", stroke_width=1.8)
        v_axis = Line(center + DOWN * 2.15, center + UP * 2.15, color="#334155", stroke_width=1.8)

        # Wave axes on the right
        ax = Axes(
            x_range=[0, 2 * np.pi + 0.35, np.pi / 2],
            y_range=[-1.25, 1.25, 0.5],
            x_length=6.9,
            y_length=radius * 2.5,
            axis_config={"color": "#475569", "stroke_width": 2.0, "include_tip": True},
        )
        ax.shift(RIGHT * 2.55 + DOWN * 0.35)
        lbl_pi = VGroup(
            Text("π/2", font_size=14, color="#64748b").next_to(ax.c2p(np.pi / 2, 0), DOWN, buff=0.14),
            Text("π", font_size=14, color="#64748b").next_to(ax.c2p(np.pi, 0), DOWN, buff=0.14),
            Text("3π/2", font_size=14, color="#64748b").next_to(ax.c2p(3 * np.pi / 2, 0), DOWN, buff=0.14),
            Text("2π", font_size=14, color="#64748b").next_to(ax.c2p(2 * np.pi, 0), DOWN, buff=0.14),
        )

        self.play(Create(circle), Create(h_axis), Create(v_axis), Create(ax), FadeIn(lbl_pi), run_time=1.2)

        def circle_pt(ang: float) -> np.ndarray:
            return center + np.array([radius * np.cos(ang), radius * np.sin(ang), 0.0])

        def dynamic_scene() -> VGroup:
            ang = theta.get_value()
            p_circ = circle_pt(ang)
            p_proj = np.array([p_circ[0], center[1], 0.0])
            p_wave = ax.c2p(ang, np.sin(ang))

            rad_line = Line(center, p_circ, color="#fbbf24", stroke_width=3.2)
            sin_bar = Line(p_proj, p_circ, color="#38bdf8", stroke_width=4.6)
            cos_bar = Line(center, p_proj, color="#34d399", stroke_width=3.6)
            arc = Arc(radius=0.45, start_angle=0.0, angle=max(0.01, ang), arc_center=center, color="#fbbf24", stroke_width=2.2)

            conn = DashedLine(p_circ, p_wave, color="#38bdf8", stroke_width=1.8, dash_length=0.11, stroke_opacity=0.8)
            wave_bar = Line(ax.c2p(ang, 0), p_wave, color="#38bdf8", stroke_width=3.2)

            d_circ = Dot(p_circ, radius=0.085, color="#fbbf24")
            d_wave = Dot(p_wave, radius=0.085, color="#38bdf8")

            # Live sine curve & faint cosine curve
            g = VGroup(arc, cos_bar, sin_bar, rad_line, conn, wave_bar)
            if ang > 0.04:
                sin_curve = ax.plot(np.sin, x_range=[0.0, ang, 0.04], color="#38bdf8", stroke_width=4.2)
                cos_curve = ax.plot(np.cos, x_range=[0.0, ang, 0.04], color="#34d399", stroke_width=2.0, stroke_opacity=0.42)
                g.add(cos_curve, sin_curve)

            g.add(d_circ, d_wave)
            return g

        live = always_redraw(dynamic_scene)

        readout = always_redraw(
            lambda: VGroup(
                Text(f"θ = {np.degrees(theta.get_value()):5.1f}°", font_size=20, color="#fbbf24"),
                Text(f"sin(θ) = {np.sin(theta.get_value()):+.2f}", font_size=20, color="#38bdf8"),
                Text(f"cos(θ) = {np.cos(theta.get_value()):+.2f}", font_size=20, color="#34d399"),
            ).arrange(RIGHT, buff=0.65).to_corner(UR, buff=0.45)
        )

        self.add(live, readout)
        self.play(theta.animate.set_value(2 * np.pi), run_time=6.4, rate_func=linear)
        self.wait(0.8)
