"""Tests for Trademark Conflict Precheck API."""
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.engine import _normalize, _generate_variants, _classify_industry, _compute_risk, _risk_level, analyze_name

def test_normalize():
    print("=== Normalize ===")
    assert _normalize("  Cool-Aid!  ") == "coolaid"
    print("Strips special chars ✓")
    assert _normalize("NIKE") == "nike"
    print("Lowercases ✓")
    assert _normalize("") == ""
    print("Empty → empty ✓")
    print()

def test_variants():
    print("=== Variant Generation ===")
    variants = _generate_variants("Koolaid")
    names = [v.variant for v in variants]
    print(f"Generated {len(variants)} variants for 'Koolaid'")
    assert len(variants) >= 3
    print("  ≥3 variants ✓")
    has_c_sub = any("c" in v.variant for v in variants if "substitute" in v.method)
    print(f"  C/K substitution found: {has_c_sub}")
    print()

def test_classification():
    print("=== Nice Classification ===")
    classes = _classify_industry("mobile app for food delivery and restaurant ordering")
    print(f"'food delivery app' → {len(classes)} classes")
    assert len(classes) >= 2
    class_nums = [c.class_number for c in classes]
    print(f"  Classes: {class_nums}")
    assert 9 in class_nums or 42 in class_nums or 43 in class_nums
    print("  Tech/food class found ✓")

    classes = _classify_industry("luxury leather handbags and wallets")
    class_nums = [c.class_number for c in classes]
    print(f"'leather handbags' → Classes: {class_nums}")
    assert 18 in class_nums
    print("  Leather goods (18) found ✓")
    print()

def test_risk_scoring():
    print("=== Risk Scoring ===")
    variants = _generate_variants("X")
    score, factors = _compute_risk("X", variants, None)
    print(f"'X' (1 char) → score={score}")
    assert score >= 25
    print("  Short name penalty ✓")

    variants = _generate_variants("Zyvoxtranel")
    score, factors = _compute_risk("Zyvoxtranel", variants, None)
    print(f"'Zyvoxtranel' (unique) → score={score}")
    assert score < 30
    print("  Unique name = low risk ✓")

    variants = _generate_variants("eShopPro")
    score, factors = _compute_risk("eShopPro", variants, "ecommerce software platform")
    print(f"'eShopPro' (generic tech) → score={score}")
    assert score >= 30
    print("  Generic prefix+suffix+crowded class = higher risk ✓")
    print()

def test_risk_levels():
    print("=== Risk Levels ===")
    assert _risk_level(0) == "none"
    assert _risk_level(15) == "low"
    assert _risk_level(35) == "moderate"
    assert _risk_level(55) == "high"
    assert _risk_level(75) == "critical"
    print("All levels correct ✓")
    print()

def test_full_analysis():
    print("=== Full Analysis ===")
    async def _run():
        result = await analyze_name("KoolKart", "online shopping platform")
        print(f"Name: {result.name}")
        print(f"Risk: {result.risk_level} ({result.risk_score})")
        print(f"Phonetic: {result.phonetic_code}")
        print(f"Variants: {len(result.phonetic_variants)}")
        print(f"Classes: {[c.class_number for c in result.suggested_classes]}")
        print(f"Tips: {len(result.search_tips)}")
        print(f"Factors: {result.risk_factors}")
        assert result.risk_score > 0
        assert len(result.phonetic_variants) > 0
        assert len(result.search_tips) > 0
        print("Full analysis complete ✓")
    asyncio.run(_run())
    print()

def test_app_import():
    print("=== App Import ===")
    from app.main import app
    print(f"App: {app.title} ✓")
    print()

if __name__ == "__main__":
    print("=" * 50)
    print("Trademark Conflict Precheck — Tests")
    print("=" * 50)
    print()
    test_normalize()
    test_variants()
    test_classification()
    test_risk_scoring()
    test_risk_levels()
    test_full_analysis()
    test_app_import()
    print("=" * 50)
    print("ALL TESTS PASSED")
    print("=" * 50)
