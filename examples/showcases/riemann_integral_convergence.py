"""Smooth Riemann sum convergence to a definite integral area."""

from manim import *
import numpy as np


class RiemannConvergence(Scene):
    def construct(self):
        self.camera.background_color = "#090d18"

        title = Text("Riemann Sum Convergence", font_size=36, color="#f8fafc").to_corner(UL, buff=0.45)
        subtitle = Text("Refining Partition Width Δx → 0 Reveals Exact Area", font_size=18, color="#94a3b8")
        subtitle.next_to(title, DOWN, aligned_edge=LEFT, buff=0.12)

        ax = Axes(
            x_range=[0, 6.2, 1],
            y_range=[0, 3.6, 1],
            x_length=10.6,
            y_length=4.7,
            axis_config={"color": "#64748b", "stroke_width": 2.2, "include_tip": True},
        ).shift(DOWN * 0.65)

        def f(x: float) -> float:
            return 1.75 + 0.92 * np.sin(1.15 * x) + 0.36 * np.cos(2.3 * x)

        curve = ax.plot(f, x_range=[0.2, 5.9, 0.03], color=[TEAL, BLUE, PURPLE], stroke_width=4.8)
        curve_label = Text("f(x) = 1.75 + 0.92 sin(1.15x) + 0.36 cos(2.3x)", font_size=17, color="#7dd3fc")
        curve_label.next_to(ax, UP, buff=0.14).align_to(ax, RIGHT)

        def make_badge(n_rects: int, dx: float, approx: float, col: str) -> VGroup:
            box = RoundedRectangle(
                width=4.1, height=0.88, corner_radius=0.14,
                fill_color="#0f172a", fill_opacity=0.9,
                stroke_color=col, stroke_width=2.0,
            )
            txt = Text(f"N = {n_rects:2d}   Δx = {dx:.3f}   Area ≈ {approx:.3f}", font_size=17, color="#f8fafc")
            txt.move_to(box.get_center())
            return VGroup(box, txt).to_corner(UR, buff=0.4)

        self.play(Write(title), FadeIn(subtitle), Create(ax), run_time=1.0)
        self.play(Create(curve), FadeIn(curve_label), run_time=1.2)

        a, b = 0.5, 5.5
        steps = [1.0, 0.5, 0.25, 0.125, 0.0625]
        rects = None
        badge = None

        for idx, dx in enumerate(steps):
            n_r = int(round((b - a) / dx))
            xs = np.arange(a, b, dx)
            approx = float(np.sum([f(float(x)) * dx for x in xs]))
            new_rects = ax.get_riemann_rectangles(
                curve,
                x_range=[a, b],
                dx=dx,
                input_sample_type="left",
                stroke_width=0.9 if dx >= 0.25 else 0.3,
                stroke_color="#090d18",
                fill_opacity=0.72,
                color=[TEAL_B, BLUE_C, PURPLE_B],
            )
            col = "#2dd4bf" if idx < 2 else ("#38bdf8" if idx < 4 else "#c084fc")
            new_badge = make_badge(n_r, dx, approx, col)

            if rects is None:
                self.play(Create(new_rects), FadeIn(new_badge), run_time=1.0)
            else:
                self.play(
                    ReplacementTransform(rects, new_rects),
                    ReplacementTransform(badge, new_badge),
                    run_time=1.05,
                    rate_func=rate_functions.ease_in_out_cubic,
                )
            rects = new_rects
            badge = new_badge
            self.wait(0.28)

        # Final smooth exact area glow
        exact_area = ax.get_area(curve, x_range=[a, b], color=[TEAL, BLUE, PURPLE], opacity=0.78)
        fine_xs = np.linspace(a, b, 500)
        exact_val = float(np.trapezoid([f(float(x)) for x in fine_xs], fine_xs))
        exact_badge = make_badge(999, 0.0, exact_val, "#34d399")
        exact_badge[1].become(
            Text(f"Exact Integral  ∫ f(x) dx ≈ {exact_val:.3f}", font_size=17, color="#6ee7b7").move_to(
                exact_badge[0].get_center()
            )
        )

        self.play(
            ReplacementTransform(rects, exact_area),
            ReplacementTransform(badge, exact_badge),
            run_time=1.2,
        )
        self.wait(0.8)
