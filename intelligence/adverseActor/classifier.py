"""One frozen CPU SVM, loaded once per service; margins are not probabilities."""
import hashlib
import json
import math
from pathlib import Path

from intelligence.entityExtraction.contract import EntityExtractionError
from .features import FEATURE_VERSION, contexts, features

DEFAULT_MODEL_DIR = Path(__file__).parent / "models" / "precision-v1"


class AdverseActorClassifier:
    def __init__(self, model_dir=None):
        import joblib
        import sklearn

        directory = Path(model_dir) if model_dir else DEFAULT_MODEL_DIR
        try:
            self._manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
            model_path = directory / "model.joblib"
            digest = hashlib.sha256(model_path.read_bytes()).hexdigest()
            m = self._manifest
            if (m["featureVersion"] != FEATURE_VERSION or m["modelSha256"] != digest or
                    m["sklearnVersion"] != sklearn.__version__ or
                    m["comparison"] != "margin > threshold"):
                raise ValueError("Incompatible actor model artifact/runtime")
            self._threshold = float(m["threshold"])
            if not math.isfinite(self._threshold):
                raise ValueError("Nonfinite actor threshold")
            # Only load the locally packaged, checksum-verified trusted artifact.
            self._model = joblib.load(model_path)
            if list(self._model.classes_) != [False, True]:
                raise ValueError("Unexpected actor class order")
            self._version = hashlib.sha256(json.dumps(m, sort_keys=True).encode()).hexdigest()
        except Exception as error:
            raise EntityExtractionError("Cannot load adverse actor model: " + str(error)) from error

    @property
    def metadata(self):
        # Per-record provenance only. Training IDs, evaluation notes and runtime
        # compatibility details stay in the model's packaged manifest.
        keys = ("modelVersion", "modelSha256", "threshold", "comparison", "labelStatus")
        return {"calculationVersion": self._version,
                **{key: self._manifest[key] for key in keys}}

    def score_rows(self, rows):
        if not rows:
            return []
        values = self._model.decision_function([features(row) for row in rows])
        if len(values) != len(rows) or not all(math.isfinite(float(v)) for v in values):
            raise EntityExtractionError("Invalid adverse actor model output")
        return [float(value) for value in values]

    def predict_rows(self, rows):
        return [value > self._threshold for value in self.score_rows(rows)]

    def classify_scores(self, *, title, body, entities):
        article = {"title": title or "", "body": body or ""}
        rows = [{**entity, "contexts": contexts(article, entity)} for entity in entities]
        return self.score_rows(rows)

    def classify(self, *, title, body, entities):
        return [score > self._threshold for score in self.classify_scores(
            title=title, body=body, entities=entities)]
