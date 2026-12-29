import sys

sys.path.insert(0, "proof")
import cart  # noqa: E402

assert cart.total([1, 2]) == 3
assert cart.total([100], 50) == 50
