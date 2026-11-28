"""Offline language detection for 16 kHz speech."""
from math import exp, log
from pathlib import Path

import numpy as np
import onnxruntime as ort


class SpokenLanguageDetector:
    def __init__(self, directory, languages):
        directory = Path(directory)
        self.labels = (directory / "lid-labels.txt").read_text().split()
        self.supported = tuple(self.labels.index(code) for code in languages)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(directory / "lid-ecapa-voxlingua107.int8.onnx"),
            sess_options=options, providers=["CPUExecutionProvider"],
        )

    def detect(self, samples):
        if len(samples) < 12_800:
            return None
        pcm = np.asarray(samples[:160_000], dtype=np.float32)[None, :] / 32768
        scores = self.session.run(["logp"], {"wav": pcm})[0][0]
        supported = max(self.supported, key=scores.__getitem__)
        if scores[supported] >= log(0.3):
            return self.labels[supported]
        strongest = int(scores.argmax())
        # Only report an unsupported language when there is strong evidence for it.
        if scores[strongest] >= log(0.75):
            return self.labels[strongest]
        # A close match among all labels can still be clear among the enabled languages.
        weight = exp(scores[supported])
        enabled_weight = sum(exp(scores[index]) for index in self.supported)
        if weight >= 0.05 and weight >= 0.7 * enabled_weight:
            return self.labels[supported]
        return None
