"""Count how often each word appears in a text."""


def count_words(text):
    """Return a dictionary mapping each word to its frequency.

    Words are compared case‑insensitively and stripped of common punctuation.
    """
    counts = {}
    for word in text.split():
        # Remove surrounding punctuation and normalize case
        word = word.strip(".,!?").lower()
        counts[word] = counts.get(word, 0) + 1
    return counts


def top_n(counts, n):
    """Return a list of the *n* most common words sorted by descending frequency.

    Each element is a ``(word, count)`` tuple.
    """
    # Sort by count descending, then by word for deterministic order
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]


# --- CHECKS (do not edit below) ---
if __name__ == "__main__":
    c = count_words("The cat. the dog! The cat?")
    assert c == {"the": 3, "cat": 2, "dog": 1}, c
    assert top_n(c, 2) == [("the", 3), ("cat", 2)], top_n(c, 2)
    print("All checks passed")
