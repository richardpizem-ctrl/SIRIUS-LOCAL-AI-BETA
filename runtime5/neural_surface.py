"""Local CPU neural presentation ranker trained on synthetic priority examples."""

import os
from math import tanh

# Four inputs, four tanh units and one linear output. First weight is the bias.
_HIDDEN = (
    (-0.25917735, 0.29701212, 0.19993020, 0.11061582, -0.03950058),
    (0.29152108, -0.16132651, -0.19673289, -0.16913139, -0.27656870),
    (-0.06823436, -0.24877455, -0.04019939, -0.28966128, 0.06828770),
    (-0.04210266, -0.30305423, -0.31359351, 0.17474754, 0.03660450),
)
_OUTPUT = (0.21615146, 0.40846995, -0.57657188, -0.45082348, -0.33488285)

def presentation_order(payload, use_relations):
    if os.environ.get("SIRIUS_NEURAL_SURFACE", "1") == "0":
        return None
    entity = (payload.get("entity") or "").casefold()

    def score(claim):
        inputs = (
            1.0,
            float(claim["subject"].casefold() == entity),
            float(claim["object"].casefold() == entity),
            float(any("sentence" in item for item in claim["evidence"])),
            float(claim["relation"].casefold() in use_relations),
        )
        activations = (1.0, *(tanh(sum(w * x for w, x in zip(unit, inputs))) for unit in _HIDDEN))
        return sum(w * x for w, x in zip(_OUTPUT, activations))

    return [claim["id"] for claim in sorted(payload["claims"], key=score, reverse=True)]
