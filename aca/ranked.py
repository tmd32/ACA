"""Compete complete scalar or pair streams under a bounded search budget."""

from compression import zstd

from . import alphabets, phrases, units16, utf8

P = zstd.CompressionParameter


def _strong(tokens, goal):
    """Try distinct match finders. A higher level need not give a shorter frame."""
    levels = (19, 17, 16) if goal == "fast" else (22, 17, 16)
    if goal == "smallest":
        levels += (19,)
    for level in levels:
        yield zstd.compress(tokens, level=level), f"level_{level}_groups"
    # Short matches in high-entropy identifier columns can cost more than
    # literals. This candidate also has a cheaper inverse on those columns.
    yield zstd.compress(tokens, options={P.compression_level: 6, P.min_match: 6}), "min6_groups"


def _alphabet_trial(tokens, feature, size, goal, kernels, use_phrases):
    from .solid import ALPHABET_ANS, ALPHABET_ZSTD

    table, stream, k = alphabets.project(tokens, feature, size, kernels)
    details = {"alphabet_bytes": len(table), "rank_bytes": len(stream)}
    best = None
    tried = 0
    for frame, setting in _strong(stream, goal):
        tried += 1
        if best is None or len(frame) < len(best):
            best, name = frame, setting
        del frame
    if use_phrases and hasattr(kernels, "encode_ranked"):
        model = phrases.encode_ranks(
            stream, k, kernels.encode_ranked, candidates=getattr(kernels, "phrase_candidates", None)
        )
        if model and len(model[0]) < len(best):
            return ALPHABET_ANS, table + model[0], {**details, **model[1]}, tried
    return ALPHABET_ZSTD, table + best, {**details, name: 1}, tried


def trials(data, feature, goal, kernels, *, allow_phrases=True, allow_alphabets=False):
    """Yield the strongest complete frame, then lighter choices only if requested."""
    from .solid import UNITS16_ANS, UNITS16_ZSTD, UTF8_ANS, UTF8_ZSTD

    if feature == "utf8":
        tokens = utf8.transform(data, kernels, allow_short=allow_alphabets)
        kind, ans, label = UTF8_ZSTD, UTF8_ANS, "scalars"
    else:
        tokens = units16.transform(data, kernels, allow_short=allow_alphabets)
        kind, ans, label = UNITS16_ZSTD, UNITS16_ANS, "symbols"
    if not tokens:
        return
    count = int.from_bytes(tokens[:2], "little")
    counts = {label: count, "transformed_bytes": len(tokens)}
    best = fallback = None
    tried = 0
    for frame, setting in _strong(tokens, goal):
        tried += 1
        if goal == "fast" and setting == "level_16_groups":
            fallback = frame
        if best is None or len(frame) < len(best):
            best, name = frame, setting
        del frame
    use_phrases = allow_phrases and goal == "smallest" and hasattr(kernels, "encode_phrases")
    details = {name: 1}
    if use_phrases:
        model = phrases.encode_tokens(
            tokens,
            goal,
            kernels.encode_phrases,
            candidates=getattr(kernels, "phrase_candidates", None),
        )
        if model and len(model[0]) < len(best):
            kind = ans
            best, details = model
        del model
    if (
        allow_alphabets
        and count >= 32
        and (len(tokens) <= 8 << 20 or count >= len(tokens) // 2048)
        and (hasattr(kernels, "remap_ranks") or len(tokens) <= 1 << 20 or count <= 240)
    ):
        method, packed, metadata, more = _alphabet_trial(
            tokens, feature, len(data), goal, kernels, use_phrases
        )
        tried += more
        if len(packed) < len(best):
            yield method, packed, {**counts, **metadata, "zstd_trials": tried}
            if goal != "fast":
                return
        del packed
    yield kind, best, {**counts, **details, "zstd_trials": tried}
    if goal != "fast":
        return
    # The caller only resumes after the first frame lost a measured race.
    # Prefer longer matches before falling back to the ordinary candidate.
    light = zstd.compress(tokens, options={P.compression_level: 19, P.min_match: 5})
    counts["zstd_trials"] = tried + 1
    if light != best:
        yield kind, light, {**counts, "min5_groups": 1}
    if fallback is not None and fallback not in (best, light):
        yield kind, fallback, {**counts, "level_16_groups": 1}
