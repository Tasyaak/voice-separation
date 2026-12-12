import numpy as np
import pytest

from voice_separation.svd import full_svt


def test_svt_shrinks_signed_diagonal_and_discards_equality():
    above = np.nextafter(1.0, 2.0)
    diagonal = np.array([-4.0, np.nextafter(1.0, 0.0), 1.0, above, 0.0])
    result = full_svt(np.diag(diagonal), 1.0)
    np.testing.assert_array_equal(result.matrix, np.diag([-3.0, 0, 0, above - 1, 0]))
    np.testing.assert_array_equal(result.singular_values, [3.0, above - 1])


@pytest.mark.parametrize("shape", [(5, 8), (8, 5)])
def test_svt_on_rotated_rectangular_matrix(shape):
    rng = np.random.default_rng(17)
    left, _ = np.linalg.qr(rng.normal(size=(shape[0], 3)))
    right, _ = np.linalg.qr(rng.normal(size=(shape[1], 3)))
    matrix = (left * [5.0, 3.0, 0.5]) @ right.T
    result = full_svt(matrix, 1.0)
    np.testing.assert_allclose(result.matrix, (left * [4.0, 2.0, 0.0]) @ right.T, atol=1e-14)
    np.testing.assert_allclose(result.singular_values, [4.0, 2.0])
    np.testing.assert_allclose(full_svt(matrix, 0.0).matrix, matrix, atol=1e-14)


@pytest.mark.parametrize("matrix", [np.zeros((3, 2)), np.eye(3)])
def test_svt_can_remove_every_mode(matrix):
    result = full_svt(matrix, 2)
    np.testing.assert_array_equal(result.matrix, np.zeros_like(matrix))
    assert result.singular_values.shape == (0,)


@pytest.mark.parametrize("threshold", [-1, np.nan, np.inf])
def test_svt_rejects_invalid_threshold(threshold):
    with pytest.raises(ValueError, match="threshold"):
        full_svt(np.eye(2), threshold)
