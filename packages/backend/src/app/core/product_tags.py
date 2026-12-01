"""商品と分類例をTF-IDFベクトルで照合し、公開時の業務タグを決定する。"""

import json
import math
from collections import Counter
from functools import lru_cache

from app.core.catalog import asset_tags
from app.core.catalog_rank import CONCEPTS, METHODS, normalize, terms
from app.core.diagnostics import asset_object
from app.core.openapi import path_items
from app.schemas.metadata import AssetTagDictionary
from tsugite_db.models import DirectoryTree

DICTIONARY_KEY = "product-tags"
DEFAULT_DEFINITIONS = {name: " ".join(examples) for name, *examples in CONCEPTS}


def tag_dictionary(db):
    row = db.get(DirectoryTree, DICTIONARY_KEY)
    if row is None:
        return AssetTagDictionary(definitions=DEFAULT_DEFINITIONS)
    return AssetTagDictionary(definitions=json.loads(row.units), revision=row.revision)


@lru_cache(maxsize=8)
def fit(definitions):
    """タグごとの代表文書から語の逆文書頻度と単位ベクトルを学習する。"""
    samples = {name: terms(normalize(name + " " + description)) for name, description in definitions}
    frequency = Counter(word for sample in samples.values() for word in sample)
    weights = {word: 1 + math.log((1 + len(samples)) / (1 + count)) for word, count in frequency.items()}
    prototypes = {}
    for name, sample in samples.items():
        norm = math.sqrt(math.fsum(weights[word] ** 2 for word in sample))
        prototypes[name] = {word: weights[word] / norm for word in sample}
    return weights, prototypes


def asset_texts(asset):
    spec = asset_object(asset, "spec")
    yield asset.name
    yield asset.summary
    info = spec.get("info", {})
    yield info.get("title", "")
    yield info.get("description", "")
    for tag in spec.get("tags", []):
        yield tag["name"] + " " + tag.get("description", "")
    for path, item in path_items(spec):
        yield path
        for method, operation in item.items():
            if method in METHODS:
                yield " ".join(
                    [operation.get(key, "") for key in ("operationId", "summary", "description")]
                    + operation.get("tags", [])
                )


def classify(asset, definitions):
    weights, prototypes = fit(tuple(sorted(definitions.items())))
    scores: dict[str, float] = {}
    for text in asset_texts(asset):
        features = terms(normalize(text)) & weights.keys()
        if not features:
            continue
        norm = math.sqrt(math.fsum(weights[term] ** 2 for term in features))
        for name, prototype in prototypes.items():
            score = (
                math.fsum(prototype[term] * weights[term] for term in features & prototype.keys()) / norm
            )
            if score >= 0.25:
                scores[name] = max(scores.get(name, 0.0), score)
    return sorted(scores, key=lambda name: (-scores[name], name))[:20]


def classify_publication(db, asset):
    if not asset.auto_classified and asset_tags(asset):
        return
    labels = classify(asset, tag_dictionary(db).definitions)
    asset.tags = json.dumps(labels, ensure_ascii=False)
    asset.auto_classified = True
