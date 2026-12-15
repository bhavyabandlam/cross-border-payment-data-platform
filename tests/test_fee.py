def calculate_fee(amount):
    return amount * 0.02


def test_calculate_fee():
    result = calculate_fee(10000)

    assert result == 200


def test_zero_amount():
    result = calculate_fee(0)

    assert result == 0


def test_small_amount():
    result = calculate_fee(500)

    assert result == 10
