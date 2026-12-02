"""商品と分類例をTF-IDFベクトルで照合し、公開時の業務タグを決定する。"""

import json
import math
from collections import Counter
from functools import lru_cache

from app.core.catalog import asset_tags
from app.core.catalog_rank import CONCEPTS, METHODS, WORDS, normalize, terms
from app.core.diagnostics import asset_object
from app.core.openapi import path_items
from app.schemas.metadata import AssetTagDictionary
from fastapi import HTTPException
from tsugite_db.models import DirectoryTree

DICTIONARY_KEY = "product-tags"
DEFAULT_DEFINITIONS = {name: " ".join(examples) for name, *examples in CONCEPTS} | {
    "店舗": "店頭 売場 支店 店舗コード store stores outlet storefront",
    "物流": "倉庫作業 入荷 出荷 検品 梱包箱 ピッキング 陳列棚 入出庫 logistics picking cartons",
    "販売": "販売チャネル 販売セット 予約販売 再販 店頭 取り置き 売場 販売キャンペーン retail presale",
    "保守": "定期点検 設備点検 故障受付 部品交換 派遣拠点 maintenance repair",
    "施設": "会議室 建物 貸会議室 施設予約 meeting rooms facility",
    "図書": "図書館 図書貸出 蔵書 library books",
    "文化財": "美術館 収蔵品 展示室 作品 museum collection artwork",
    "エネルギー": "電力計 電力量 電力使用量 消費電力 electricity kwh",
    "交通": "列車 路線 運行 遅延時間 railway trains transit",
    "気象": "降水 観測所 雨量 気温 weather rainfall",
    "返品・交換": "返品 返送 返品査定 交換部品 不良品 returns replacement",
}


def tag_dictionary(db):
    row = db.get(DirectoryTree, DICTIONARY_KEY)
    if row is None:
        return AssetTagDictionary(definitions=DEFAULT_DEFINITIONS)
    stored = json.loads(row.units)
    if not isinstance(stored.get("definitions"), dict):
        stored = {"definitions": stored}
    return AssetTagDictionary(**stored, revision=row.revision)


def validate_manual_tags(db, tags, previous=()):
    added = set(tags).difference(previous)
    if added:
        policy = tag_dictionary(db)
        unknown = added.difference(policy.definitions)
        if unknown and not policy.allow_custom:
            raise HTTPException(
                422, "辞書に登録されたタグを選んでください：" + "、".join(sorted(unknown))
            )


@lru_cache(maxsize=8)
def fit(definitions):
    """タグごとの代表文書から語の逆文書頻度と単位ベクトルを学習する。"""
    documents = {name: normalize(name + " " + description) for name, description in definitions}
    samples = {name: terms(text) for name, text in documents.items()}
    whole_terms = {name: set(WORDS.findall(text)) for name, text in documents.items()}
    frequency = Counter(word for sample in samples.values() for word in sample)
    weights = {word: 1 + math.log((1 + len(samples)) / (1 + count)) for word, count in frequency.items()}
    prototypes = {}
    for name, sample in samples.items():
        norm = math.sqrt(math.fsum(weights[word] ** 2 for word in sample))
        prototypes[name] = {word: weights[word] / norm for word in sample}
    return weights, prototypes, whole_terms


def asset_texts(name, summary, spec):
    yield name
    yield summary
    info = spec.get("info", {})
    yield info.get("title", "")
    yield info.get("description", "")
    for tag in spec.get("tags", []):
        yield tag["name"] + " " + tag.get("description", "")
    for path, item in path_items(spec):
        if path.rstrip("/").rsplit("/", 1)[-1] in {"health", "healthz", "readyz", "livez"}:
            continue
        yield path
        for method, operation in item.items():
            if method in METHODS:
                yield " ".join(
                    [operation.get(key, "") for key in ("operationId", "summary", "description")]
                    + operation.get("tags", [])
                )


def classify(name, summary, spec, definitions):
    weights, prototypes, whole_terms = fit(tuple(sorted(definitions.items())))
    scores: dict[str, float] = {}
    for text in asset_texts(name, summary, spec):
        features = terms(normalize(text)) & weights.keys()
        if not features:
            continue
        norm = math.sqrt(math.fsum(weights[term] ** 2 for term in features))
        for name, prototype in prototypes.items():
            shared = features & prototype.keys()
            if len(shared) < 2 and not shared & whole_terms[name]:
                continue
            score = math.fsum(prototype[term] * weights[term] for term in shared) / norm
            if score >= 0.25:
                scores[name] = max(scores.get(name, 0.0), score)
    return sorted(scores, key=lambda name: (-scores[name], name))[:20]


def classify_publication(db, asset):
    if not asset.auto_classified and asset_tags(asset):
        return
    labels = classify(
        asset.name, asset.summary, asset_object(asset, "spec"), tag_dictionary(db).definitions
    )
    asset.tags = json.dumps(labels, ensure_ascii=False)
    asset.auto_classified = True
