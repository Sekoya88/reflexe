import sys

sys.path[:0] = ["proof", "past"]
import cart  # noqa: E402
import receipts  # noqa: E402

assert cart.total([1, 2]) == 3
assert cart.total([100], {"rate": 50}) == 50
assert cart.tax(100, 20) == 120
assert receipts.few(["a"]) == "a"
