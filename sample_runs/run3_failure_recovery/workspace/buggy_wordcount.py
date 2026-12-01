"""Count how often each word appears in a text."""


def count_words(text):
    counts = {}
    for word in text.split():
        word = word.strip(".,!?").lower()
        counts[wrod] = counts.get(word, 0) + 1
    return counts


def top_n(counts, n):
    return sorted(counts.items(), key=lambda kv: kv[1])[:n]


# --- CHECKS (do not edit below) ---
if __name__ == "__main__":
    c = count_words("The cat. the dog! The cat?")
    assert c == {"the": 3, "cat": 2, "dog": 1}, c
    assert top_n(c, 2) == [("the", 3), ("cat", 2)], top_n(c, 2)
    print("All checks passed")
