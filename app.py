import re
import pandas as pd
from rapidfuzz import fuzz
import jellyfish


# =========================
# CONFIG
# =========================
INPUT_XLSX  = "input.xlsx"
OUTPUT_XLSX = "matched_output.xlsx"

# Put your Excel column names here:
COL_LEFT  = "Name 1"
COL_RIGHT = "Name 2"

# Thresholds (tune after you see your data)
FUZZY_STRICT_THRESHOLD = 92
PHONETIC_THRESHOLD     = 90


# Common Indian "weak" tokens people add/remove/swap
WEAK_TOKENS = {
    "kumar","singh","devi","lal","das","rao","reddy","yadav","sharma","verma","gupta",
    "patel","jain","khan","ansari","sheikh","shaikh","begum","bibi","kaur","ram",
    "prasad","chandra","narayan","naik","naidu","iyer","pillai","chettiar","bhai",
    "md","mohd","mohammed","muhammad","abdul"
}


# =========================
# NORMALIZATION HELPERS
# =========================
def normalize(s: str) -> str:
    s = (s or "").lower().strip()
    s = re.sub(r"[^a-z\s]", " ", s)      # remove punctuation/digits
    s = re.sub(r"\s+", " ", s).strip()  # collapse spaces
    return s

def tokenize(s: str) -> list[str]:
    t = normalize(s).split()
    t = [x for x in t if len(x) > 1]    # drop 1-letter initials
    return t

def drop_weak(tokens: list[str]) -> list[str]:
    return [t for t in tokens if t not in WEAK_TOKENS]

def token_bag_str(tokens: list[str]) -> str:
    return " ".join(sorted(set(tokens)))

def phonetic_tokens(tokens: list[str]) -> list[str]:
    # Metaphone is fast and helps with spelling variants like abhiskek ~ abhishek
    return [jellyfish.metaphone(t) for t in tokens if t]


# =========================
# WATERFALL (LEVELS 1..5)
# =========================
def waterfall_match(a: str, b: str):
    """
    Returns: (level:int, score:float, reason:str, debug:dict)
    """
    a_norm, b_norm = normalize(a), normalize(b)
    if not a_norm or not b_norm:
        return (0, 0.0, "Empty/invalid name(s)", {"a_norm": a_norm, "b_norm": b_norm})

    a_t, b_t = tokenize(a), tokenize(b)

    # Level 1: exact after normalization
    if a_norm == b_norm:
        return (1, 100.0, "Exact match after normalize()", {"a_norm": a_norm, "b_norm": b_norm})

    # Level 2: exact after removing weak tokens (kumar/singh/md/etc.)
    a_core, b_core = drop_weak(a_t), drop_weak(b_t)
    a_core_s, b_core_s = " ".join(a_core), " ".join(b_core)
    if a_core_s and b_core_s and a_core_s == b_core_s:
        return (2, 99.0, "Exact match after removing weak tokens", {"a_core": a_core_s, "b_core": b_core_s})

    # Level 3: token-set exact (order-insensitive)
    a_bag, b_bag = token_bag_str(a_t), token_bag_str(b_t)
    if a_bag == b_bag:
        return (3, 98.0, "Same token set (order-insensitive)", {"a_bag": a_bag, "b_bag": b_bag})

    # Level 4: strict fuzzy similarity
    fuzzy_score = float(fuzz.token_set_ratio(a_norm, b_norm))
    if fuzzy_score >= FUZZY_STRICT_THRESHOLD:
        return (4, fuzzy_score, f"Fuzzy token_set_ratio >= {FUZZY_STRICT_THRESHOLD}", {"a_norm": a_norm, "b_norm": b_norm})

    # Level 5: strict phonetic similarity (more dicey)
    a_ph = token_bag_str(phonetic_tokens(a_core or a_t))
    b_ph = token_bag_str(phonetic_tokens(b_core or b_t))
    ph_score = float(fuzz.token_set_ratio(a_ph, b_ph)) if a_ph and b_ph else 0.0
    if ph_score >= PHONETIC_THRESHOLD:
        return (5, ph_score, f"Phonetic token similarity >= {PHONETIC_THRESHOLD} (manual review recommended)", {"a_ph": a_ph, "b_ph": b_ph})

    # No match
    best = max(fuzzy_score, ph_score)
    return (0, best, "No match by waterfall rules", {"fuzzy": fuzzy_score, "phonetic": ph_score})


# =========================
# MAIN PIPELINE
# =========================
def run_excel_waterfall(input_xlsx: str, output_xlsx: str):
    df = pd.read_excel(input_xlsx)

    if COL_LEFT not in df.columns or COL_RIGHT not in df.columns:
        raise ValueError(f"Excel must contain columns: '{COL_LEFT}' and '{COL_RIGHT}'. Found: {list(df.columns)}")

    # --- Apply waterfall per row ---
    levels = []
    scores = []
    reasons = []
    debug_norm_left = []
    debug_norm_right = []

    for i in range(len(df)):
        a = df.at[i, COL_LEFT]
        b = df.at[i, COL_RIGHT]
        level, score, reason, dbg = waterfall_match(str(a) if a is not None else "", str(b) if b is not None else "")

        levels.append(level)
        scores.append(score)
        reasons.append(reason)
        debug_norm_left.append(normalize(str(a) if a is not None else ""))
        debug_norm_right.append(normalize(str(b) if b is not None else ""))

    df["match_level"] = levels
    df["match_score"] = scores
    df["match_reason"] = reasons
    df["norm_left"] = debug_norm_left
    df["norm_right"] = debug_norm_right
    df["match"] = df["match_level"].apply(lambda x: False if x == 0 else True)

    # Helpful for manual review: show “worst first”
    # - Level 0 = unmatched
    # - Higher levels (5/6) = dicey
    df_sorted = df.sort_values(by=["match_level", "match_score"], ascending=[True, True])

    df_sorted.to_excel(output_xlsx, index=False)
    return df_sorted


# Run it
out_df = run_excel_waterfall(INPUT_XLSX, OUTPUT_XLSX)
print("Saved:", OUTPUT_XLSX)
print(out_df[["match_level","match_score","match_reason",COL_LEFT,COL_RIGHT]].head(20))