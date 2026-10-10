"""The two stage-1 figures, plus the diagram embedded in the README."""

import xml.etree.ElementTree as ET
from pathlib import Path

from pngdiff import assert_same_png
from sketchgram import render, render_png

ROOT = Path(__file__).resolve().parents[1]

FIGURES = [
    (
        ROOT / "examples" / "stage1_c_shared_latent.yaml",
        ROOT / "examples" / "stage1_c_shared_latent.png",
        [
            "STAGE 1 CONDITIONAL VAE",
            "MRI ENCODER",
            "CT ENCODER",
            "SHARED CT DECODER",
            "z_mri",
            "z_ct",
            "β·KL",
            "λs · L_shared",
            "CT_pred",
            "CT_recon",
            "stop-grad: teacher not pulled",
            "LOSSES · experiment C",
        ],
    ),
    (
        ROOT / "examples" / "stage1_claude.yaml",
        ROOT / "examples" / "stage1_claude.png",
        [
            "code by CLAUDE",
            "MRI ENCODER E_A",
            "CT ENCODER E_B",
            "CT DECODER D_B",
            "z_A",
            "z_B",
            "0.01 · KL",
            "coarse CT",
            "JUDGES",
            "AT TEST TIME",
            "262,144 numbers",
        ],
    ),
    (
        ROOT / "docs" / "overview.yaml",
        ROOT / "docs" / "overview.png",
        ["sketchgram", "no model in the loop", "Virgil + Mali"],
    ),
]


def test_figures_render_the_same_svg_and_png_that_are_committed():
    for spec, png_path, phrases in FIGURES:
        svg = render(spec)
        assert render(spec) == svg
        ET.fromstring(svg)
        for phrase in phrases:
            assert phrase in svg, phrase
        fresh = render_png(spec, scale=2)
        assert fresh.startswith(b"\x89PNG\r\n\x1a\n")
        assert_same_png(fresh, png_path.read_bytes(), spec.name)
