import re
from types import SimpleNamespace

from intelligence.entityExtraction.modelAdapters import ModelAdapter
from intelligence.entityExtraction.text import collect_mentions, prepare_news


def test_gliner21_preserves_boundary_and_tail_mentions():
    name = "Example Bank"
    body = " ".join(["word"] * 383 + [name] + ["word"] * 400 + [name])

    def split_words(text):
        return ((match[0], *match.span()) for match in re.finditer(r"\S+", text))

    def predict_entities(text, labels, threshold):
        assert len(list(split_words(text))) <= 384
        return [
            {
                "start": match.start(),
                "end": match.end(),
                "label": "organization",
                "score": 0.95,
            }
            for match in re.finditer(name, text)
        ]

    adapter = ModelAdapter.__new__(ModelAdapter)
    adapter.key = "gliner21"
    adapter.model = SimpleNamespace(
        data_processor=SimpleNamespace(
            config=SimpleNamespace(max_len=384, max_width=12),
            words_splitter=split_words,
        ),
        predict_entities=predict_entities,
    )
    # The outer tokenizer can count fewer tokens than GLiNER's word splitter.
    adapter.tokenizer = lambda text, **kwargs: {
        "offset_mapping": [(0, len(text))],
        "input_ids": [0],
    }

    mentions = collect_mentions(prepare_news(None, body), adapter)

    assert [(item["field"], item["field_start"], item["field_end"]) for item in mentions] == [
        ("body", match.start(), match.end()) for match in re.finditer(name, body)
    ]
