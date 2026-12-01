"""Small statistics helpers."""


def average(numbers):
    """Return the arithmetic mean of *numbers*.

    If *numbers* is empty the function returns ``0`` instead of raising a
    ``ZeroDivisionError``.
    """
    if not numbers:
        return 0
    total = 0
    for n in numbers:
        total += n
    return total / len(numbers)


def median(numbers):
    """Return the median of *numbers*.

    For an odd number of elements the middle value of the sorted list is
    returned.  For an even number of elements the median is defined as the
    arithmetic mean of the two central values.
    """
    s = sorted(numbers)
    n = len(s)
    mid = n // 2
    if n % 2 == 0:
        # Even length: average the two middle values
        return (s[mid - 1] + s[mid]) / 2
    return s[mid]


# --- CHECKS (do not edit below) ---
if __name__ == "__main__":
    assert average([1, 2, 3, 4]) == 2.5
    assert average([]) == 0, "average of an empty list should be 0"
    assert median([3, 1, 2]) == 2
    assert median([4, 1, 3, 2]) == 2.5, "median of an even-length list is the mean of the middle two"
    print("All checks passed")
