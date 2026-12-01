"""Small statistics helpers."""


def average(numbers):
    total = 0
    for n in numbers:
        total += n
    return total / len(numbers)


def median(numbers):
    s = sorted(numbers)
    mid = len(s) // 2
    if len(s) % 2 == 0:
        return s[mid]
    return s[mid]


# --- CHECKS (do not edit below) ---
if __name__ == "__main__":
    assert average([1, 2, 3, 4]) == 2.5
    assert average([]) == 0, "average of an empty list should be 0"
    assert median([3, 1, 2]) == 2
    assert median([4, 1, 3, 2]) == 2.5, "median of an even-length list is the mean of the middle two"
    print("All checks passed")
