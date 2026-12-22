"""Compare the optional native implementation with the portable image maths."""

import numpy as np
import pytest

from mirage import compose


@pytest.mark.skipif(compose._pixels is None, reason="run make pixels to test native compositing")
def test_native_compositing_matches_portable_implementation(monkeypatch):
    rng = np.random.default_rng(112)
    # Odd sizes, views with padding and a moving mask exercise the C buffer boundaries.
    fg, bg = rng.integers(0, 256, (2, 77, 113, 3), np.uint8)[:, :, :-2]
    raw = rng.integers(0, 256, (25, 45), np.uint8)
    previous = rng.random((77, 113), dtype=np.float32)[:, :-2]
    behind = rng.random(fg.shape, dtype=np.float32) * 255
    actual_mask = compose.refine_matte(raw, fg, previous)
    actual = compose.composite(fg, previous, bg, behind)
    monkeypatch.setattr(compose, "_pixels", None)
    np.testing.assert_allclose(actual_mask, compose.refine_matte(raw, fg, previous), atol=1e-6)
    np.testing.assert_allclose(actual, compose.composite(fg, previous, bg, behind), atol=1)
