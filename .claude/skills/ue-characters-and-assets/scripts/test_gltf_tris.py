"""Run with python test_gltf_tris.py from the scripts directory."""
import unittest

import numpy as np

from gltf_tris import primitive_triangles


class PrimitiveTrianglesTest(unittest.TestCase):
    def test_indexed_and_unindexed_quad(self):
        vertices = np.array([[-1, -1, 0], [1, -1, 0], [-1, 1, 0], [1, 1, 0]])
        for mode, order, expected in (
            (4, [0, 1, 2, 2, 1, 3], [[0, 1, 2], [2, 1, 3]]),
            (5, [0, 1, 2, 3], [[0, 1, 2], [2, 1, 3]]),
            (6, [1, 3, 2, 0], [[1, 3, 2], [1, 2, 0]]),
        ):
            with self.subTest(mode=mode):
                np.testing.assert_array_equal(
                    primitive_triangles(vertices, np.array(order), mode), vertices[expected])
                np.testing.assert_array_equal(
                    primitive_triangles(vertices[order], np.arange(len(order)), mode), vertices[expected])

    def test_degenerate_connectors_are_skipped_without_resetting_strip_winding(self):
        vertices = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [3, 1, 0], [3, 0, 0], [4, 0, 0]])
        order = np.array([0, 1, 2, 2, 3, 3, 4, 5])
        np.testing.assert_array_equal(
            primitive_triangles(vertices, order, 5), vertices[[[0, 1, 2], [4, 3, 5]]])


if __name__ == "__main__":
    unittest.main()
