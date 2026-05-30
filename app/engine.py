"""Trademark conflict analysis engine.

Pure computation — no external API calls. Sub-10ms responses.
Generates phonetic variants, identifies conflict patterns,
suggests Nice classifications, and scores risk.
"""

from __future__ import annotations

import re
from metaphone import doublemetaphone
from rapidfuzz import fuzz

from .cache import cache
from .models import (
    ClassifyResponse,
    ConflictAnalysis,
    NiceClass,
    PhoneticVariant,
    VariantsResponse,
)

# ── Nice Classification (45 classes) ──────────────────────────────

NICE_CLASSES: dict[int, tuple[str, list[str]]] = {
    1: ("Chemicals", ["chemical", "adhesive", "fertilizer", "resin", "industrial"]),
    2: ("Paints", ["paint", "coating", "varnish", "dye", "ink", "pigment"]),
    3: ("Cosmetics & Cleaning", ["cosmetic", "soap", "shampoo", "perfume", "cleaning", "beauty", "skincare", "makeup"]),
    4: ("Lubricants & Fuels", ["oil", "fuel", "lubricant", "candle", "wax"]),
    5: ("Pharmaceuticals", ["pharmaceutical", "medicine", "drug", "vitamin", "supplement", "health", "medical", "dietary"]),
    6: ("Metal Goods", ["metal", "steel", "iron", "pipe", "hardware", "wire"]),
    7: ("Machinery", ["machine", "motor", "engine", "generator", "pump", "robot"]),
    8: ("Hand Tools", ["tool", "knife", "blade", "razor", "scissors", "cutlery"]),
    9: ("Electronics & Software", ["software", "app", "computer", "electronic", "phone", "tech", "digital", "data", "api", "cloud", "ai", "saas", "platform", "device", "sensor"]),
    10: ("Medical Devices", ["medical device", "surgical", "prosthetic", "diagnostic", "therapeutic"]),
    11: ("Lighting & Heating", ["lamp", "light", "heater", "cooler", "refrigerator", "oven", "hvac"]),
    12: ("Vehicles", ["vehicle", "car", "truck", "bicycle", "boat", "tire", "automotive"]),
    13: ("Firearms", ["firearm", "ammunition", "explosive", "weapon"]),
    14: ("Jewelry", ["jewelry", "watch", "gem", "precious", "gold", "silver", "diamond"]),
    15: ("Musical Instruments", ["instrument", "guitar", "piano", "drum", "music"]),
    16: ("Paper Goods", ["paper", "print", "book", "stationery", "packaging", "label"]),
    17: ("Rubber & Plastics", ["rubber", "plastic", "foam", "insulation", "packing"]),
    18: ("Leather Goods", ["leather", "luggage", "bag", "wallet", "purse", "handbag", "backpack"]),
    19: ("Building Materials", ["building", "construction", "concrete", "brick", "wood", "lumber"]),
    20: ("Furniture", ["furniture", "chair", "table", "bed", "mattress", "cabinet", "shelf"]),
    21: ("Housewares", ["kitchen", "cookware", "utensil", "glass", "ceramic", "container"]),
    22: ("Ropes & Textiles", ["rope", "net", "tent", "tarp", "fiber", "raw textile"]),
    23: ("Yarns & Threads", ["yarn", "thread", "textile fiber"]),
    24: ("Fabrics", ["fabric", "textile", "linen", "towel", "blanket", "curtain"]),
    25: ("Clothing", ["clothing", "apparel", "shirt", "shoe", "hat", "dress", "fashion", "wear", "footwear", "sneaker"]),
    26: ("Lace & Embroidery", ["lace", "embroidery", "ribbon", "button", "zipper"]),
    27: ("Carpets", ["carpet", "rug", "mat", "flooring", "wallpaper"]),
    28: ("Games & Toys", ["game", "toy", "sport", "gaming", "puzzle", "doll", "fitness"]),
    29: ("Meat & Dairy", ["meat", "fish", "poultry", "dairy", "cheese", "butter", "egg", "protein"]),
    30: ("Staple Foods", ["coffee", "tea", "cocoa", "sugar", "rice", "flour", "bread", "cereal", "pasta", "chocolate", "candy", "snack", "spice", "sauce"]),
    31: ("Fresh Produce", ["fruit", "vegetable", "seed", "plant", "flower", "grain", "agriculture", "farm"]),
    32: ("Beverages", ["beverage", "drink", "beer", "water", "juice", "soda", "energy drink"]),
    33: ("Alcoholic Beverages", ["wine", "spirit", "liquor", "whiskey", "vodka", "alcohol"]),
    34: ("Tobacco", ["tobacco", "cigar", "cigarette", "vape", "smoker"]),
    35: ("Advertising & Business", ["advertising", "marketing", "consulting", "business", "management", "retail", "ecommerce", "agency", "brand"]),
    36: ("Insurance & Finance", ["insurance", "finance", "banking", "investment", "real estate", "mortgage", "crypto", "fintech"]),
    37: ("Construction & Repair", ["construction", "repair", "installation", "maintenance", "plumbing", "electrical"]),
    38: ("Telecommunications", ["telecom", "broadcasting", "streaming", "communication", "internet", "network"]),
    39: ("Transportation", ["transport", "shipping", "delivery", "logistics", "travel", "storage", "freight"]),
    40: ("Manufacturing", ["manufacturing", "processing", "printing", "custom", "fabrication"]),
    41: ("Education & Entertainment", ["education", "training", "entertainment", "publishing", "media", "podcast", "course", "event", "conference"]),
    42: ("Technology Services", ["technology", "web", "hosting", "development", "research", "engineering", "design", "it", "cybersecurity", "analytics"]),
    43: ("Food Services", ["restaurant", "cafe", "catering", "bar", "hotel", "hospitality", "food service"]),
    44: ("Medical Services", ["medical", "dental", "veterinary", "therapy", "healthcare", "clinic", "pharmacy", "wellness"]),
    45: ("Legal & Security", ["legal", "attorney", "security", "detective", "licensing", "compliance"]),
}

# ── Letter substitution patterns for conflict detection ───────────

_SUBSTITUTIONS: list[tuple[str, str]] = [
    ("c", "k"), ("k", "c"), ("ph", "f"), ("f", "ph"),
    ("y", "i"), ("i", "y"), ("ee", "ea"), ("ea", "ee"),
    ("oo", "u"), ("u", "oo"), ("x", "ks"), ("ks", "x"),
    ("ck", "k"), ("k", "ck"), ("z", "s"), ("s", "z"),
    ("w", "wh"), ("wh", "w"), ("j", "g"), ("g", "j"),
    ("ie", "y"), ("ey", "ie"), ("ou", "ow"), ("ow", "ou"),
    ("ai", "ay"), ("ay", "ai"), ("qu", "kw"), ("kw", "qu"),
    ("tion", "shun"), ("sion", "shun"),
]

# ── Common risky patterns ─────────────────────────────────────────

_GENERIC_PREFIXES = ["e", "i", "my", "go", "get", "the", "pro", "max", "top", "best", "super", "ultra", "mega", "hyper", "smart", "quick", "fast", "easy", "one", "all"]
_GENERIC_SUFFIXES = ["ly", "ify", "ize", "hub", "lab", "labs", "io", "ai", "app", "tech", "net", "now", "plus", "pro", "go", "up", "box", "kit", "pad", "bit"]


# ── Core functions ────────────────────────────────────────────────

def _normalize(name: str) -> str:
    """Normalize brand name for analysis."""
    return re.sub(r"[^a-z0-9]", "", name.lower().strip())


def _generate_variants(name: str) -> list[PhoneticVariant]:
    """Generate phonetic and visual variants of a brand name."""
    normalized = _normalize(name)
    variants: list[PhoneticVariant] = []
    seen: set[str] = {normalized}

    # 1. Letter substitutions
    for old, new in _SUBSTITUTIONS:
        if old in normalized:
            variant = normalized.replace(old, new, 1)
            if variant not in seen:
                seen.add(variant)
                sim = fuzz.ratio(normalized, variant)
                variants.append(PhoneticVariant(
                    variant=variant, method=f"substitute {old}→{new}", similarity=sim
                ))

    # 2. Vowel removal (common in brand names: Flickr, Tumblr)
    vowel_stripped = re.sub(r"[aeiou]", "", normalized)
    if vowel_stripped and vowel_stripped not in seen and len(vowel_stripped) >= 3:
        seen.add(vowel_stripped)
        variants.append(PhoneticVariant(
            variant=vowel_stripped, method="vowel removal",
            similarity=fuzz.ratio(normalized, vowel_stripped),
        ))

    # 3. Double letter collapse (Grammarly → Gramarly)
    collapsed = re.sub(r"(.)\1+", r"\1", normalized)
    if collapsed != normalized and collapsed not in seen:
        seen.add(collapsed)
        variants.append(PhoneticVariant(
            variant=collapsed, method="double letter collapse",
            similarity=fuzz.ratio(normalized, collapsed),
        ))

    # 4. Common prefix/suffix additions
    for suffix in ["s", "er", "ly", "io", "ai"]:
        v = normalized + suffix
        if v not in seen:
            seen.add(v)
            variants.append(PhoneticVariant(
                variant=v, method=f"add suffix -{suffix}",
                similarity=fuzz.ratio(normalized, v),
            ))

    # Sort by similarity descending, keep top 15
    variants.sort(key=lambda v: v.similarity, reverse=True)
    return variants[:15]


def _classify_industry(description: str) -> list[NiceClass]:
    """Suggest Nice classifications from a business/product description."""
    desc_lower = description.lower()
    matches: list[NiceClass] = []

    for class_num, (title, keywords) in NICE_CLASSES.items():
        score = 0.0
        matched_keywords = 0
        for kw in keywords:
            if kw in desc_lower:
                matched_keywords += 1
                # Longer keyword matches are more specific = higher weight
                score += len(kw) * 10

        if matched_keywords > 0:
            confidence = min(100.0, score)
            matches.append(NiceClass(
                class_number=class_num, title=title, confidence=round(confidence, 1)
            ))

    matches.sort(key=lambda m: m.confidence, reverse=True)
    return matches[:5]


def _compute_risk(name: str, variants: list[PhoneticVariant], industry: str | None) -> tuple[int, list[str]]:
    """Compute overall conflict risk score and identify risk factors."""
    normalized = _normalize(name)
    factors: list[str] = []
    score = 0

    # 1. Name length — very short names are harder to protect
    if len(normalized) <= 3:
        score += 25
        factors.append("Very short name (3 chars or fewer) — hard to protect, likely conflicts exist")
    elif len(normalized) <= 5:
        score += 10
        factors.append("Short name — higher chance of existing similar marks")

    # 2. Generic prefix/suffix usage
    for prefix in _GENERIC_PREFIXES:
        if normalized.startswith(prefix) and len(normalized) > len(prefix):
            score += 15
            factors.append(f"Uses generic prefix '{prefix}' — common in trademark applications, crowded space")
            break

    for suffix in _GENERIC_SUFFIXES:
        if normalized.endswith(suffix) and len(normalized) > len(suffix):
            score += 10
            factors.append(f"Uses generic suffix '{suffix}' — many existing marks share this pattern")
            break

    # 3. Dictionary word — real words are very hard to trademark
    common_words = {"apple", "amazon", "delta", "sun", "star", "blue", "green", "red", "gold", "silver", "cloud", "sky", "ocean", "river", "wolf", "eagle", "lion", "tiger", "bear", "fox", "hawk"}
    if normalized in common_words:
        score += 30
        factors.append("Common dictionary word — extremely crowded trademark space")

    # 4. High-similarity variants exist
    high_sim_count = sum(1 for v in variants if v.similarity >= 80)
    if high_sim_count >= 5:
        score += 20
        factors.append(f"{high_sim_count} high-similarity variants found — many potential conflicts")
    elif high_sim_count >= 3:
        score += 10
        factors.append(f"{high_sim_count} high-similarity variants — moderate conflict risk")

    # 5. Phonetic ambiguity
    primary, secondary = doublemetaphone(normalized)
    if secondary and secondary != primary:
        score += 10
        factors.append(f"Phonetically ambiguous — could be heard as multiple names (codes: {primary}, {secondary})")

    # 6. Industry risk — some classes are extremely crowded
    crowded_classes = {9, 25, 35, 41, 42}  # tech, clothing, business, entertainment, tech services
    if industry:
        classes = _classify_industry(industry)
        for c in classes[:2]:
            if c.class_number in crowded_classes:
                score += 15
                factors.append(f"Filing in Class {c.class_number} ({c.title}) — one of the most crowded trademark classes")
                break

    if not factors:
        factors.append("No major risk factors identified — name appears relatively distinctive")

    return min(100, score), factors


def _risk_level(score: int) -> str:
    if score >= 70:
        return "critical"
    elif score >= 50:
        return "high"
    elif score >= 30:
        return "moderate"
    elif score >= 10:
        return "low"
    return "none"


def _generate_search_tips(name: str, variants: list[PhoneticVariant]) -> list[str]:
    """Generate recommended search queries for USPTO TESS."""
    normalized = _normalize(name)
    primary, secondary = doublemetaphone(normalized)

    tips = [
        f'Search USPTO TESS for exact match: "{name}"',
        f'Search with wildcard: "{normalized}*" and "*{normalized}"',
    ]

    if secondary and secondary != primary:
        tips.append(f"Search phonetic code: {primary} (primary) and {secondary} (alternate)")

    # Top 3 most similar variants
    top_variants = [v for v in variants if v.similarity >= 70][:3]
    for v in top_variants:
        tips.append(f'Search for sound-alike: "{v.variant}" ({v.method})')

    tips.append("Check WIPO Global Brand Database for international conflicts")
    return tips


# ── Public API ────────────────────────────────────────────────────

async def analyze_name(name: str, industry: str | None = None) -> ConflictAnalysis:
    """Full trademark conflict analysis."""
    cache_key = f"analyze:{_normalize(name)}:{(industry or '').lower()}"
    cached = await cache.get(cache_key)
    if cached is not None:
        return cached.model_copy(update={"cached": True})

    normalized = _normalize(name)
    primary, secondary = doublemetaphone(normalized)
    phonetic_code = f"{primary}" + (f"/{secondary}" if secondary and secondary != primary else "")

    variants = _generate_variants(name)
    risk_score, risk_factors = _compute_risk(name, variants, industry)

    suggested_classes = _classify_industry(industry) if industry else []
    search_tips = _generate_search_tips(name, variants)

    result = ConflictAnalysis(
        name=name,
        normalized=normalized,
        risk_level=_risk_level(risk_score),
        risk_score=risk_score,
        risk_factors=risk_factors,
        phonetic_code=phonetic_code,
        phonetic_variants=variants,
        suggested_classes=suggested_classes,
        search_tips=search_tips,
        cached=False,
    )
    await cache.set(cache_key, result, ttl=86400)  # 24h — names don't change
    return result


async def get_variants(name: str) -> VariantsResponse:
    """Just the phonetic/visual variants."""
    cache_key = f"variants:{_normalize(name)}"
    cached = await cache.get(cache_key)
    if cached is not None:
        return cached.model_copy(update={"cached": True})

    variants = _generate_variants(name)
    result = VariantsResponse(name=name, variants=variants, cached=False)
    await cache.set(cache_key, result, ttl=86400)
    return result


async def classify_description(description: str) -> ClassifyResponse:
    """Suggest Nice classifications from description."""
    cache_key = f"classify:{description.lower().strip()[:100]}"
    cached = await cache.get(cache_key)
    if cached is not None:
        return cached.model_copy(update={"cached": True})

    classes = _classify_industry(description)
    result = ClassifyResponse(description=description, suggested_classes=classes, cached=False)
    await cache.set(cache_key, result, ttl=86400)
    return result
