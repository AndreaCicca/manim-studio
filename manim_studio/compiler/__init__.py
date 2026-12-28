"""Compiler package for converting 2D Manim CE scripts into editable ManimStudio projects."""

from manim_studio.compiler.decompiler import decompile_mobject, flatten_mobjects
from manim_studio.compiler.manim_compiler import (
    CompileResult,
    CompilerDiagnostic,
    compile_manim_code,
    compile_manim_file,
    list_scenes_in_source,
)

__all__ = [
    "CompileResult",
    "CompilerDiagnostic",
    "compile_manim_code",
    "compile_manim_file",
    "decompile_mobject",
    "flatten_mobjects",
    "list_scenes_in_source",
]
