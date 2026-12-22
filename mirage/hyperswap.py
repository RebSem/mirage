"""HyperSwap 1C 256 adapter for Deep-Live-Cam's aligned crop interface."""

import logging
from pathlib import Path

import cv2
import numpy as np

from mirage.paths import models_dir

# FaceFusion's arcface_128 five-point template, scaled to the native crop.
TEMPLATE = 256 * np.array([
    [0.36167656, 0.40387734], [0.63696719, 0.40235469], [0.50019687, 0.56044219],
    [0.38710391, 0.72160547], [0.61507734, 0.72034453],
], dtype=np.float32)


def model_path() -> Path:
    return models_dir() / "hyperswap_1c_256_coreml.onnx"


class HyperSwap:
    input_size = (256, 256)

    def __init__(self) -> None:
        import onnxruntime as ort

        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        options.inter_op_num_threads = 1
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        options.add_session_config_entry("session.inter_op.allow_spinning", "0")
        coreml = ("CoreMLExecutionProvider", {
            "ModelFormat": "MLProgram",
            "MLComputeUnits": "ALL",
            "SpecializationStrategy": "FastPrediction",
            "AllowLowPrecisionAccumulationOnGPU": "1",
        })
        self.session = ort.InferenceSession(
            str(model_path()), sess_options=options, providers=[coreml, "CPUExecutionProvider"]
        )
        logging.getLogger(__name__).info("HyperSwap 1C 256 loaded with %s", self.session.get_providers())

    def get(self, frame: np.ndarray, target_face, source_face, *, paste_back: bool) -> tuple[np.ndarray, np.ndarray]:
        if paste_back:
            raise ValueError("Mirage handles paste-back in the frame processor")
        matrix, _ = cv2.estimateAffinePartial2D(
            np.asarray(target_face.kps, np.float32), TEMPLATE, method=cv2.RANSAC, ransacReprojThreshold=100
        )
        face = cv2.warpAffine(frame, matrix, self.input_size, flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REPLICATE)
        blob = cv2.dnn.blobFromImage(face, 1 / 127.5, self.input_size, (127.5,) * 3, swapRB=True)
        identity = np.ascontiguousarray(source_face.normed_embedding, np.float32).reshape(1, 512)
        rgb = self.session.run(["output"], {"source": identity, "target": blob})[0][0]
        bgr = (rgb[::-1].transpose(1, 2, 0) + 1) * 127.5
        return np.clip(bgr, 0, 255).astype(np.uint8), matrix
