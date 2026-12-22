"""Prepare FaceFusion's HyperSwap 1C 256 for Core ML, using local weights."""

import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory

import onnx

SOURCE_SHA256 = "5528c2d76fe9986c99d829278987ef9f3a630cb606db7628d02b57b330f406a5"


def use_broadcasting(model: onnx.ModelProto) -> None:
    """Let Add and Mul broadcast channel vectors without materializing a full feature map."""
    graph = model.graph
    vectors = {node.output[0]: node.input[0] for node in graph.node if node.op_type == "Expand"}
    for node in graph.node:
        for index, name in enumerate(node.input):
            if name in vectors:
                if node.op_type not in ("Add", "Mul"):
                    raise ValueError(f"Unexpected Expand consumer {node.op_type}")
                node.input[index] = vectors[name]

    # In the pinned graph these Shape nodes exist only to feed Expand.
    keep = [node for node in graph.node if node.op_type not in ("Shape", "Expand")]
    del graph.node[:]
    graph.node.extend(keep)
    del graph.value_info[:]


def build(source: Path, destination: Path) -> None:
    with source.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SOURCE_SHA256:
            raise ValueError(f"Expected the original HyperSwap 1C 256 model in {source}")
    model = onnx.load(source)
    use_broadcasting(model)
    model = onnx.shape_inference.infer_shapes(model, strict_mode=True)
    onnx.checker.check_model(model)
    # Mirage selects the model by filename. Only publish a complete file.
    with TemporaryDirectory(dir=destination.parent) as tmp:
        output = Path(tmp) / destination.name
        onnx.save(model, output)
        output.replace(destination)


if __name__ == "__main__":
    models = Path(__file__).resolve().parents[1] / "models"
    build(models / "hyperswap_1c_256.onnx", models / "hyperswap_1c_256_coreml.onnx")
