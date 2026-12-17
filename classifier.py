"""Turns image-recognition labels (or typed text) into a waste category.

The phone runs MobileNet in the browser and sends the top predictions here.
This module maps those labels to a waste category and adds disposal advice.
Keeping the rules on the server makes them easy to test and to extend.
"""
import re

CATEGORIES = {
    "paper": {
        "name": "Paper & Cardboard",
        "recyclable": True,
        "stream": "recycle",
        "bin": "Blue bin (paper)",
        "tip": "Keep it dry and clean. Flatten boxes. Greasy or food-soiled paper is NOT recyclable.",
    },
    "can": {
        "name": "Metal Can",
        "recyclable": True,
        "stream": "recycle",
        "bin": "Blue bin (metal)",
        "tip": "Empty and rinse it. Crushing saves space. Labels can stay on.",
    },
    "plastic": {
        "name": "Plastic",
        "recyclable": True,
        "stream": "recycle",
        "bin": "Blue bin (plastic)",
        "tip": "Rinse it and check the recycling number. Soft plastic bags usually go to special drop-offs.",
    },
    "glass": {
        "name": "Glass",
        "recyclable": True,
        "stream": "recycle",
        "bin": "Glass bin",
        "tip": "Empty and rinse. Remove lids. Do not include broken window glass or mirrors.",
    },
    "organic": {
        "name": "Organic / Food Waste",
        "recyclable": False,
        "stream": "compost",
        "bin": "Green bin / compost",
        "tip": "Not recyclable, but compostable. Keep it free of plastic and packaging.",
    },
    "general": {
        "name": "General Waste",
        "recyclable": False,
        "stream": "landfill",
        "bin": "General waste bin",
        "tip": "Cannot be recycled or composted. Reduce or reuse where possible.",
    },
}

# Order matters: more specific categories are listed first.
KEYWORDS = {
    "can": [
        "milk can", "can opener", "tin opener", "tin can", "beer can", "soda can",
        "pop can", "aluminum", "aluminium", "tin", "oil filter", "steel drum",
    ],
    "paper": [
        "envelope", "carton", "paper towel", "toilet tissue", "toilet paper", "tissue",
        "packet", "book jacket", "dust cover", "menu", "comic book", "newspaper",
        "magazine", "binder", "cardboard", "paper", "notebook paper", "crossword",
        "jigsaw puzzle", "pizza box", "cup",
    ],
    "glass": [
        "beer bottle", "wine bottle", "red wine", "beer glass", "goblet", "glass",
        "perfume", "vase", "jar",
    ],
    "plastic": [
        "pop bottle", "soda bottle", "water bottle", "plastic bag", "plastic", "pill bottle",
        "water jug", "bottle", "shampoo", "lotion", "sunscreen", "bucket", "container",
        "tub", "wrapper", "syringe", "straw", "lighter", "toy",
    ],
    "organic": [
        "banana", "orange", "lemon", "granny smith", "apple", "strawberry", "pineapple",
        "ananas", "fig", "pomegranate", "jackfruit", "custard apple", "head cabbage",
        "broccoli", "cauliflower", "zucchini", "cucumber", "bell pepper", "mushroom",
        "acorn squash", "butternut squash", "spaghetti squash", "artichoke", "corn",
        "cardoon", "hay", "bagel", "pretzel", "french loaf", "dough", "pizza", "burrito",
        "cheeseburger", "hotdog", "hot dog", "mashed potato", "guacamole", "carbonara",
        "meat loaf", "potpie", "ice cream", "eggnog", "espresso", "banana peel", "peel",
        "leftover", "food", "vegetable", "fruit", "eggshell", "coffee grounds", "tea bag",
        "bread", "rice", "noodle", "leaf", "plant",
    ],
}

MIN_CONFIDENCE = 0.15


def _compile(words):
    return [re.compile(r"\b" + re.escape(w) + r"s?\b") for w in words]


_PATTERNS = {cat: _compile(words) for cat, words in KEYWORDS.items()}


def category_for_text(text):
    """Return the category key for a label like 'milk can, can', or None."""
    text = (text or "").lower().strip()
    if not text:
        return None
    for category, patterns in _PATTERNS.items():
        if any(p.search(text) for p in patterns):
            return category
    return None


def classify_predictions(predictions):
    """predictions: [{'className': str, 'probability': float}, ...]

    Sums probabilities per category and returns the best one. If nothing
    maps to a known category confidently, returns category 'unknown' so the
    user can pick the right one by hand.
    """
    scores = {}
    top_label = {}
    for p in predictions or []:
        try:
            label = str(p.get("className", ""))
            prob = float(p.get("probability", 0))
        except (AttributeError, TypeError, ValueError):
            continue
        cat = category_for_text(label)
        if cat is None:
            continue
        scores[cat] = scores.get(cat, 0.0) + prob
        top_label.setdefault(cat, label)

    alternatives = [
        {"category": c, "score": round(s, 3)}
        for c, s in sorted(scores.items(), key=lambda kv: -kv[1])
    ]
    if not scores or max(scores.values()) < MIN_CONFIDENCE:
        return {
            "category": "unknown",
            "name": "Not sure",
            "recyclable": None,
            "stream": None,
            "bin": None,
            "tip": "Could not tell what this is. Move closer, improve the light, or choose the category yourself.",
            "confidence": round(max(scores.values()), 3) if scores else 0.0,
            "label": predictions[0].get("className") if predictions else None,
            "alternatives": alternatives,
        }

    best = alternatives[0]["category"]
    return {
        "category": best,
        **CATEGORIES[best],
        "confidence": min(1.0, alternatives[0]["score"]),
        "label": top_label[best],
        "alternatives": alternatives,
    }


def classify_text(text):
    cat = category_for_text(text)
    if cat is None:
        return None
    return {"category": cat, **CATEGORIES[cat], "confidence": 1.0, "label": text}
