"""Essence of Linear Algebra style 2D grid transformation showcase."""

from manim import *
import numpy as np


class LinearTransformationShowcase(Scene):
    def construct(self):
        self.camera.background_color = "#090d18"

        # Dim static background grid for spatial reference
        bg_plane = NumberPlane(
            x_range=[-8, 8, 1],
            y_range=[-5, 5, 1],
            background_line_style={"stroke_color": "#1e293b", "stroke_width": 1.2, "stroke_opacity": 0.6},
            axis_config={"stroke_color": "#334155", "stroke_width": 1.5, "stroke_opacity": 0.7},
        )
        # Vibrant foreground grid that warps smoothly under each matrix
        plane = NumberPlane(
            x_range=[-8, 8, 1],
            y_range=[-5, 5, 1],
            background_line_style={"stroke_color": "#38bdf8", "stroke_width": 2.0, "stroke_opacity": 0.68},
            faded_line_style={"stroke_color": "#1d4ed8", "stroke_width": 1.0, "stroke_opacity": 0.25},
            faded_line_ratio=2,
            axis_config={"stroke_color": "#94a3b8", "stroke_width": 2.2},
        )

        # Unit square showing area scaling (determinant)
        unit_square = Polygon(
            [0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0],
            color="#facc15",
            fill_color="#facc15",
            fill_opacity=0.22,
            stroke_width=2.6,
        )
        i_hat = Arrow([0, 0, 0], [1, 0, 0], buff=0, color="#34d399", stroke_width=5.2, max_tip_length_to_length_ratio=0.24)
        j_hat = Arrow([0, 0, 0], [0, 1, 0], buff=0, color="#fb7185", stroke_width=5.2, max_tip_length_to_length_ratio=0.24)

        def make_hud(label: str, row1: str, row2: str, det_str: str, accent: str) -> VGroup:
            card = RoundedRectangle(
                width=4.4, height=1.55, corner_radius=0.14,
                fill_color="#0f172a", fill_opacity=0.88,
                stroke_color=accent, stroke_width=2.0,
            )
            t_lbl = Text(label, font_size=18, color=accent)
            t_m1 = Text(row1, font_size=21, color="#f8fafc")
            t_m2 = Text(row2, font_size=21, color="#f8fafc")
            t_det = Text(det_str, font_size=16, color="#cbd5e1")
            txt = VGroup(t_lbl, VGroup(t_m1, t_m2).arrange(DOWN, buff=0.06), t_det).arrange(DOWN, buff=0.12, aligned_edge=LEFT)
            txt.move_to(card.get_center())
            return VGroup(card, txt).to_corner(UL, buff=0.35)

        hud = make_hud("Identity", "[ 1.0   0.0 ]", "[ 0.0   1.0 ]", "det(A) = 1.00   (Unit Area)", "#38bdf8")

        self.play(Create(bg_plane, run_time=0.6), Create(plane, run_time=1.0))
        self.play(FadeIn(unit_square), GrowArrow(i_hat), GrowArrow(j_hat), FadeIn(hud), run_time=0.9)

        world = VGroup(plane, unit_square, i_hat, j_hat)

        # Transformation 1: Horizontal Shear (area preserved, det = 1)
        m_shear = np.array([[1.0, 1.0], [0.0, 1.0]])
        hud_shear = make_hud("Horizontal Shear", "[ 1.0   1.0 ]", "[ 0.0   1.0 ]", "det(A) = 1.00   (Area Preserved)", "#34d399")
        self.play(
            world.animate.apply_matrix(m_shear),
            ReplacementTransform(hud, hud_shear),
            run_time=2.0,
            rate_func=rate_functions.ease_in_out_cubic,
        )
        self.wait(0.6)

        # Transformation 2: Rotation + Stretch on top of shear
        m_rot_scale = np.array([[1.15, -0.55], [0.55, 1.05]])
        det_val = float(np.linalg.det(m_rot_scale @ m_shear))
        hud_rot = make_hud("Rotate & Stretch", "[ 1.15  0.60 ]", "[ 0.55  1.60 ]", f"det(A) = {det_val:.2f}   (Area Scaled)", "#fbbf24")
        self.play(
            world.animate.apply_matrix(m_rot_scale),
            ReplacementTransform(hud_shear, hud_rot),
            run_time=2.2,
            rate_func=rate_functions.ease_in_out_cubic,
        )
        self.wait(0.7)

        # Return smoothly to Identity via exact matrix inverse
        m_inv = np.linalg.inv(m_rot_scale @ m_shear)
        hud_id = make_hud("Back to Identity", "[ 1.0   0.0 ]", "[ 0.0   1.0 ]", "det(A) = 1.00   (Inverse Applied)", "#38bdf8")
        self.play(
            world.animate.apply_matrix(m_inv),
            ReplacementTransform(hud_rot, hud_id),
            run_time=2.0,
            rate_func=rate_functions.ease_in_out_cubic,
        )
        self.wait(0.6)
