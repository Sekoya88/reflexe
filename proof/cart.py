"""An invented change, to see where GitHub shows the notes. It is never merged."""


def total(prices, coupon=None):
    amount = sum(prices)
    if coupon and coupon.get("old"):
        raise ValueError("this coupon is too old")
    if coupon:
        amount = amount * (100 - coupon["rate"]) / 100
    return round(amount, 2)


def tax(amount, rate):
    if rate < 0:
        return amount
    return amount + amount * rate / 100
