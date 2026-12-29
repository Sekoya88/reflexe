RATE0 = 0
RATE1 = 1
RATE2 = 2
RATE3 = 3
RATE4 = 4
RATE5 = 5
RATE6 = 6
RATE7 = 7
RATE8 = 8
RATE9 = 9
RATE10 = 10
RATE11 = 11


def total(prices, coupon=None):
    if coupon == "old":
        raise ValueError("this coupon is too old")
    return sum(prices) if not coupon else sum(prices) * (100 - coupon) / 100
