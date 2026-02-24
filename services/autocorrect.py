"""
Smart Context-Aware Autocorrect Service
Layer 1: SymSpell - fast word-level correction
Layer 2: Intent/context understanding - fixes sentence logic

Handles Hyderabad-specific places, intents like navigation, food, weather, etc.
"""

from symspellpy import SymSpell, Verbosity
from typing import Tuple, List, Optional
import os
import re
from services.logger import get_logger

logger = get_logger(__name__)

# ─────────────────────────────────────────────
# LAYER 1: SymSpell Setup
# ─────────────────────────────────────────────

sym_spell = SymSpell(max_dictionary_edit_distance=2, prefix_length=7)
CUSTOM_DICT_PATH = "data/hyderabad_dictionary.txt"

HYDERABAD_VOCABULARY = {
    # Major areas
    "Gachibowli": 100000, "Madhapur": 90000, "HITECH": 85000, "HITEC": 85000,
    "Kondapur": 80000, "Kukatpally": 80000, "Miyapur": 75000, "Ameerpet": 75000,
    "Begumpet": 70000, "Secunderabad": 95000, "Banjara": 80000, "Jubilee": 80000,
    "Mehdipatnam": 70000, "Dilsukhnagar": 75000, "Uppal": 70000, "Habsiguda": 65000,
    "Tarnaka": 65000, "Koti": 70000, "Abids": 70000, "Nampally": 65000,
    "Lakdikapul": 60000, "Panjagutta": 65000, "Somajiguda": 60000, "Erragadda": 60000,
    "Moosapet": 55000, "Balanagar": 55000, "JNTU": 70000, "Nizampet": 55000,
    "Bachupally": 50000, "Kompally": 50000, "Shamshabad": 60000, "RGIA": 70000,
    "Malakpet": 60000, "Chaderghat": 60000, "Tolichowki": 55000, "Shaikpet": 50000,
    "Manikonda": 55000, "Attapur": 50000, "Rajendra": 60000, "Nanakramguda": 55000,
    "Gowlidoddi": 45000, "Raidurg": 50000, "Kokapet": 45000, "Narsingi": 45000,
    "Serilingampally": 50000, "Hafeezpet": 45000, "Chandanagar": 50000,
    "Lingampally": 50000, "Patancheru": 45000, "KPHB": 60000, "Moosarambagh": 45000,
    "Saidabad": 50000, "Yakutpura": 45000, "Bahadurpura": 45000, "Falaknuma": 50000,
    "Hayathnagar": 45000, "Vanasthalipuram": 45000, "Nagole": 55000,
    "Karmanghat": 45000, "Champapet": 45000, "Chintal": 40000, "Alwal": 45000,
    "Bolaram": 40000, "Yapral": 40000, "Sainikpuri": 45000, "ECIL": 55000,
    "Nacharam": 45000, "Boduppal": 40000, "Ghatkesar": 40000, "Medchal": 45000,
    # Landmarks
    "Charminar": 100000, "Golconda": 95000, "Hussain": 80000, "Sagar": 75000,
    "Ramoji": 80000, "Birla": 75000, "Mandir": 70000, "Chowmahalla": 60000,
    "Palace": 65000, "Mecca": 60000, "Masjid": 55000, "Durgam": 50000,
    "Cheruvu": 45000, "Shilparamam": 50000, "Prasads": 55000, "Wonderla": 50000,
    # Roads
    "Outer": 60000, "Ring": 60000, "Road": 80000, "ORR": 70000,
    "PVNR": 60000, "Expressway": 60000, "Highway": 65000, "Necklace": 45000,
    "Biodiversity": 45000, "Mindspace": 55000, "Cyber": 60000, "HITEX": 50000,
    "IKEA": 55000, "Wipro": 55000,
    # Metro & Railways
    "Metro": 70000, "Station": 70000, "Railway": 65000, "MGBS": 60000,
    "Kachiguda": 55000, "Deccan": 50000,
    # Hospitals
    "Apollo": 65000, "Yashoda": 55000, "KIMS": 50000, "Rainbow": 50000,
    "NIMS": 50000, "Osmania": 60000, "Gandhi": 55000,
    # Malls
    "Inorbit": 60000, "GVK": 55000, "Forum": 55000, "Manjeera": 45000,
    # IT
    "TCS": 60000, "Infosys": 60000, "Microsoft": 65000, "Google": 70000,
    "Amazon": 65000, "Adibatla": 40000, "Financial": 55000,
    # Universities
    "Hyderabad": 100000, "IIIT": 60000, "Warangal": 50000, "BITS": 55000,
    # Common transport/query terms
    "traffic": 80000, "jam": 60000, "congestion": 55000, "route": 65000,
    "bus": 70000, "metro": 70000, "cab": 60000, "auto": 65000,
    "rickshaw": 55000, "nearby": 60000, "nearest": 60000, "directions": 60000,
    "distance": 60000, "weather": 70000, "restaurant": 65000, "hospital": 65000,
    "temple": 65000, "hotel": 60000, "police": 60000, "emergency": 60000,
}


# ─────────────────────────────────────────────
# LAYER 2: Intent & Context Patterns
# ─────────────────────────────────────────────

# Maps garbled/shorthand intent phrases → normalized canonical form
# Format: (regex_pattern, replacement_template)
# Use None as replacement to signal "keep corrected words, just reorder"
INTENT_PATTERNS = [

    # ── Navigation / Directions ──────────────────────────────────────────────
    # "gachibowli to charminar route show" → "show route from Gachibowli to Charminar"
    (
        r"(?P<from>[\w\s]+?)\s+to\s+(?P<to>[\w\s]+?)\s+(?:route|path|way|directions?|how\s+to\s+go|raste|kaise\s+jaun)",
        "show route from {from} to {to}"
    ),
    # "how go hitech city from kukatpally" → "how to go from Kukatpally to HITECH City"
    (
        r"how\s+(?:do\s+i\s+)?go\s+(?P<to>[\w\s]+?)\s+from\s+(?P<from>[\w\s]+)",
        "how to go from {from} to {to}"
    ),
    # "distance gachibowli charminar" → "distance from Gachibowli to Charminar"
    (
        r"^distance\s+(?P<from>[\w]+)\s+(?P<to>[\w]+)$",
        "distance from {from} to {to}"
    ),

    # ── Traffic ─────────────────────────────────────────────────────────────
    # "traffic situation hitech" / "hitech traffic status"
    (
        r"(?P<place>[\w\s]+?)\s+traffic\s*(?:status|situation|update|now|today)?",
        "traffic update at {place}"
    ),
    (
        r"traffic\s*(?:status|situation|update|now|today)?\s+(?:at\s+|in\s+|near\s+)?(?P<place>[\w\s]+)",
        "traffic update at {place}"
    ),

    # ── Nearby Search ────────────────────────────────────────────────────────
    # "hospital near me" / "nearest hospital kukatpally" / "atm nearby gachibowli"
    (
        r"(?:nearest?|nearby|close\s+to\s+me)\s+(?P<category>[\w\s]+?)\s+(?:in|at|near|around)\s+(?P<place>[\w\s]+)",
        "find nearest {category} near {place}"
    ),
    (
        r"(?P<category>[\w\s]+?)\s+(?:near(?:\s+me)?|nearby|closest)\s+(?:in|at|around)?\s*(?P<place>[\w\s]+)?",
        "find nearest {category} near {place}"
    ),

    # ── Weather ──────────────────────────────────────────────────────────────
    (
        r"(?:weather|mausam|climate)\s+(?:in|at|of|today|now)?\s*(?P<place>[\w\s]+)?",
        "weather in {place}"
    ),
    (
        r"(?:will\s+it\s+rain|rain\s+today|barish)\s+(?:in|at)?\s*(?P<place>[\w\s]+)?",
        "will it rain today in {place}"
    ),

    # ── Food / Restaurants ───────────────────────────────────────────────────
    # "good biryani place near hitech" / "where eat gachibowli"
    (
        r"(?:good|best|top|nice)?\s*(?P<food>[\w\s]+?)\s+(?:restaurant|place|food|hotel|dhabha|dhaba|shop)s?\s+(?:near|in|at|around)\s+(?P<place>[\w\s]+)",
        "best {food} restaurants near {place}"
    ),
    (
        r"where\s+(?:to\s+)?(?:eat|have\s+food|get\s+food)\s+(?:in|at|near)\s+(?P<place>[\w\s]+)",
        "restaurants near {place}"
    ),

    # ── Bus / Transport ──────────────────────────────────────────────────────
    (
        r"(?:bus|buses?)\s+(?:from\s+)?(?P<from>[\w\s]+?)\s+to\s+(?P<to>[\w\s]+)",
        "bus from {from} to {to}"
    ),
    (
        r"(?:auto|cab|ola|uber|taxi)\s+(?:from\s+)?(?P<from>[\w\s]+?)\s+to\s+(?P<to>[\w\s]+)",
        "cab from {from} to {to}"
    ),

    # ── Metro ────────────────────────────────────────────────────────────────
    (
        r"metro\s+(?:from\s+)?(?P<from>[\w\s]+?)\s+to\s+(?P<to>[\w\s]+)",
        "metro from {from} to {to}"
    ),
    (
        r"nearest?\s+metro\s+(?:station\s+)?(?:to|near|from)?\s+(?P<place>[\w\s]+)",
        "nearest metro station near {place}"
    ),

    # ── Emergency ────────────────────────────────────────────────────────────
    (
        r"(?:emergency|urgent|help|sos)\s+(?:hospital|police|ambulance|fire)\s+(?:near|in|at)\s+(?P<place>[\w\s]+)",
        "emergency services near {place}"
    ),
]

# Compile patterns for speed
COMPILED_PATTERNS = [
    (re.compile(pat, re.IGNORECASE), repl)
    for pat, repl in INTENT_PATTERNS
]


# ─────────────────────────────────────────────
# Intent Classifier
# ─────────────────────────────────────────────

INTENT_KEYWORDS = {
    "navigation":  ["to", "from", "route", "directions", "navigate", "go", "reach", "how to go", "path", "way"],
    "traffic":     ["traffic", "jam", "congestion", "blocked", "signal"],
    "weather":     ["weather", "rain", "temperature", "mausam", "climate", "barish", "hot", "cold"],
    "food":        ["restaurant", "food", "eat", "biryani", "lunch", "dinner", "breakfast", "dhaba", "hotel", "cafe"],
    "nearby":      ["near", "nearby", "nearest", "closest", "close to", "around"],
    "transport":   ["bus", "metro", "cab", "auto", "taxi", "ola", "uber", "rickshaw"],
    "hospital":    ["hospital", "doctor", "clinic", "medical", "emergency", "ambulance"],
    "police":      ["police", "station", "crime", "theft", "help", "sos"],
    "atm_bank":    ["atm", "bank", "cash", "withdraw"],
    "fuel":        ["petrol", "fuel", "gas", "bunk", "pump"],
}

def classify_intent(text: str) -> str:
    """Classify the likely intent of a query for context-aware correction."""
    text_lower = text.lower()
    scores = {intent: 0 for intent in INTENT_KEYWORDS}
    for intent, keywords in INTENT_KEYWORDS.items():
        for kw in keywords:
            if kw in text_lower:
                scores[intent] += 1
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "general"


# ─────────────────────────────────────────────
# Context-Aware Fixer
# ─────────────────────────────────────────────

def apply_context_fixes(text: str, intent: str) -> Tuple[str, List[str]]:
    """
    Apply sentence-level context fixes based on detected intent.
    Returns (fixed_text, list_of_changes)
    """
    changes = []
    fixed = text

    # 1. Fix common shorthand expansions based on intent
    SHORTHAND_MAP = {
        "navigation": {
            r"\bfrm\b": "from", r"\btw\b": "to", r"\bvia\b": "via",
            r"\bpls\b": "please", r"\brt\b": "route",
        },
        "traffic": {
            r"\btrfk\b": "traffic", r"\bblkd\b": "blocked",
            r"\bjm\b": "jam", r"\bsgnl\b": "signal",
        },
        "weather": {
            r"\bwthr\b": "weather", r"\brn\b": "rain",
            r"\btmp\b": "temperature",
        },
        "food": {
            r"\brest\b": "restaurant", r"\bbryn\b": "biryani",
            r"\blnch\b": "lunch", r"\bdnr\b": "dinner",
        },
        "transport": {
            r"\bmet\b": "metro", r"\bauto\b": "auto",
        },
    }
    if intent in SHORTHAND_MAP:
        for pattern, replacement in SHORTHAND_MAP[intent].items():
            new = re.sub(pattern, replacement, fixed, flags=re.IGNORECASE)
            if new != fixed:
                changes.append(f"shorthand '{pattern}' → '{replacement}'")
                fixed = new

    # 2. Apply intent-aware structural fixes
    for compiled_pattern, template in COMPILED_PATTERNS:
        match = compiled_pattern.search(fixed)
        if match:
            try:
                groups = match.groupdict()
                # Strip and clean group values
                groups = {k: v.strip() if v else "" for k, v in groups.items()}
                reconstructed = template.format(**groups)
                if reconstructed.lower() != fixed.lower():
                    changes.append(f"restructured: '{fixed}' → '{reconstructed}'")
                    fixed = reconstructed
                break  # Apply only the first matching pattern
            except (KeyError, AttributeError):
                continue

    # 3. Fix missing "to" in navigation sentences
    # "show Gachibowli Charminar route" → "show Gachibowli to Charminar route"
    if intent == "navigation":
        nav_fix = re.sub(
            r"\b([\w]+)\s+([\w]+)\s+(route|directions|path|way)\b",
            lambda m: f"{m.group(1)} to {m.group(2)} {m.group(3)}"
            if "to" not in m.group(0).lower() else m.group(0),
            fixed,
            flags=re.IGNORECASE
        )
        if nav_fix != fixed:
            changes.append("added missing 'to' in navigation query")
            fixed = nav_fix

    # 4. Fix double spaces introduced by corrections
    fixed = re.sub(r"  +", " ", fixed).strip()

    return fixed, changes


# ─────────────────────────────────────────────
# SymSpell Initialization
# ─────────────────────────────────────────────

def initialize_symspell() -> bool:
    """Initialize SymSpell with English + Hyderabad custom dictionary."""
    try:
        os.makedirs("data", exist_ok=True)

        # Write Hyderabad custom dictionary
        with open(CUSTOM_DICT_PATH, 'w', encoding='utf-8') as f:
            for term, frequency in HYDERABAD_VOCABULARY.items():
                f.write(f"{term.lower()} {frequency}\n")

        # Try loading default English dictionary
        try:
            sym_spell.load_dictionary(
                "frequency_dictionary_en_82_765.txt",
                term_index=0, count_index=1
            )
            logger.info("Loaded default English dictionary")
        except Exception as e:
            logger.warning(f"Default dictionary not found, skipping: {e}")

        # Load Hyderabad custom dictionary
        sym_spell.load_dictionary(CUSTOM_DICT_PATH, term_index=0, count_index=1)
        logger.info(f"SymSpell initialized with {len(HYDERABAD_VOCABULARY)} Hyderabad terms")
        return True

    except Exception as e:
        logger.error(f"SymSpell initialization failed: {e}")
        return False


# ─────────────────────────────────────────────
# Word-Level Correction (SymSpell)
# ─────────────────────────────────────────────

# Words we should NEVER auto-correct (abbreviations, proper nouns etc.)
PROTECTED_TOKENS = {
    "to", "from", "via", "at", "in", "near", "the", "a", "an",
    "is", "are", "was", "it", "do", "go", "get", "orr", "irr",
    "pvnr", "kphb", "jntu", "ecil", "mgbs", "rgia", "iiit",
    "gvk", "tcs", "dlf", "kims", "nims", "nit",
}

def correct_word(word: str) -> str:
    """Correct a single word using SymSpell, respecting protected tokens."""
    if len(word) < 3:
        return word
    if word.lower() in PROTECTED_TOKENS:
        return word

    suggestions = sym_spell.lookup(word.lower(), Verbosity.CLOSEST, max_edit_distance=2)

    if suggestions:
        best = suggestions[0].term
        # Only accept if it's actually a different suggestion (not same word)
        if best != word.lower():
            if word.isupper():
                return best.upper()
            elif word[0].isupper():
                return best.capitalize()
            return best
    return word


def symspell_correct_text(text: str) -> Tuple[str, List[str]]:
    """Apply word-level SymSpell correction to the text."""
    corrections = []
    tokens = re.findall(r'\b\w+\b|\W+', text)
    result = []

    for token in tokens:
        if re.match(r'\w+', token):
            corrected = correct_word(token)
            if corrected.lower() != token.lower():
                corrections.append(f"{token} → {corrected}")
            result.append(corrected)
        else:
            result.append(token)

    return ''.join(result), list(dict.fromkeys(corrections))


# ─────────────────────────────────────────────
# Main Public API
# ─────────────────────────────────────────────

def autocorrect_text(text: str) -> Tuple[str, List[str]]:
    """
    Full two-layer autocorrect:
    Layer 1: SymSpell word correction
    Layer 2: Intent-aware sentence logic correction

    Returns:
        (corrected_text, list_of_all_corrections_made)
    """
    all_corrections = []

    # ── Layer 1: Word-level correction ──────────────────
    spell_corrected, spell_corrections = symspell_correct_text(text)
    all_corrections.extend(spell_corrections)

    # ── Layer 2: Intent classification + context fix ────
    intent = classify_intent(spell_corrected)
    logger.debug(f"Detected intent: {intent}")

    context_corrected, context_corrections = apply_context_fixes(spell_corrected, intent)
    all_corrections.extend(context_corrections)

    if all_corrections:
        logger.info(f"Corrections applied ({intent}): {all_corrections}")

    return context_corrected, all_corrections


def format_correction_message(corrections: List[str]) -> str:
    """Format corrections into a user-friendly message."""
    if not corrections:
        return ""
    if len(corrections) == 1:
        return f"✨ Auto-corrected: **{corrections[0]}**"
    elif len(corrections) <= 3:
        return f"✨ Auto-corrected: **{', '.join(corrections)}**"
    else:
        return f"✨ Auto-corrected **{len(corrections)} issues** in your query"


def smart_autocorrect(text: str) -> Tuple[str, str]:
    """
    Main entry point for autocorrect.

    Args:
        text: Raw user input

    Returns:
        (corrected_text, user_facing_message)
    """
    try:
        corrected, corrections = autocorrect_text(text)
        message = format_correction_message(corrections)
        return corrected, message
    except Exception as e:
        logger.error(f"Autocorrect error: {e}")
        return text, ""


# ─────────────────────────────────────────────
# Initialize on import
# ─────────────────────────────────────────────

_initialized = initialize_symspell()
if not _initialized:
    logger.warning("SymSpell initialization failed — autocorrect may be degraded")