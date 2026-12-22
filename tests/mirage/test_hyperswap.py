"""Exercise HyperSwap's crop contract and graph rewrite without downloading models."""

from types import SimpleNamespace

import numpy as np
import pytest

from mirage.hyperswap import HyperSwap, TEMPLATE


def test_hyperswap_crop_and_identity():
    def run(names, inputs):
        assert names == ["output"]
        assert inputs["source"].shape == (1, 512)
        assert inputs["source"].dtype == np.float32
        np.testing.assert_array_equal(inputs["source"][0], identity)
        assert inputs["target"].shape == (1, 3, 256, 256)
        np.testing.assert_allclose(inputs["target"][0, :, 128, 128], [1, -1, -1], atol=1e-6)
        return [inputs["target"][:, ::-1]]

    swapper = HyperSwap.__new__(HyperSwap)
    swapper.session = SimpleNamespace(run=run)
    identity = np.eye(1, 512)[0]
    frame = np.zeros((300, 300, 3), np.uint8)
    frame[:, :, 2] = 255
    crop, matrix = swapper.get(
        frame, SimpleNamespace(kps=TEMPLATE + [12, 15]), SimpleNamespace(normed_embedding=identity), paste_back=False
    )
    np.testing.assert_allclose(matrix, [[1, 0, -12], [0, 1, -15]], atol=1e-4)
    assert crop.shape == (256, 256, 3)
    np.testing.assert_array_equal(crop[128, 128], [255, 0, 0])


@pytest.mark.parametrize("operation", ["Add", "Mul"])
def test_expand_rewrite_preserves_channels(operation):
    pytest.importorskip("onnx")
    from onnx import TensorProto, helper
    from onnx.reference import ReferenceEvaluator

    from scripts.build_hyperswap import use_broadcasting

    def tensor(name, dims):
        return helper.make_tensor_value_info(name, TensorProto.FLOAT, dims)

    nodes = [
        helper.make_node("Shape", ["image"], ["dims"]),
        helper.make_node("Expand", ["channels", "dims"], ["expanded"]),
        helper.make_node(operation, ["expanded", "image"], ["output"]),
    ]
    shape = [1, 2, 3, 4]
    graph = helper.make_graph(nodes, "test", [tensor("image", shape), tensor("channels", [1, 2, 1, 1])],
                              [tensor("output", shape)])
    model = helper.make_model(graph)
    data = {"image": np.arange(24, dtype=np.float32).reshape(shape),
            "channels": np.array([0.5, -2], np.float32).reshape(1, 2, 1, 1)}
    expected = ReferenceEvaluator(model).run(None, data)[0]
    use_broadcasting(model)
    assert [node.op_type for node in model.graph.node] == [operation]
    np.testing.assert_array_equal(ReferenceEvaluator(model).run(None, data)[0], expected)
