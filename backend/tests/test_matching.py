from decimal import Decimal

from app.services.matching import parse_quantity, signature


def test_quantity_normalisation():
    assert parse_quantity("Amul Milk 500ml")[:2] == (Decimal(500), "ml")
    assert parse_quantity("Fortune Oil 1L")[:2] == (Decimal(1000), "ml")
    assert parse_quantity("Aashirvaad Atta 5 kg")[:2] == (Decimal(5000), "g")
    assert parse_quantity("Red Label Tea 0.5 kg")[:2] == (Decimal(500), "g")
    assert parse_quantity("Cola 2 x 250 ml")[:2] == (Decimal(500), "ml")
    assert parse_quantity("Mystery item")[0] is None


def test_same_product_different_wording_has_same_key():
    a = signature("Amul Milk 500ml")
    assert a.key == signature("Amul Milk (500 ml)").key == signature("AMUL  Milk 500 ML").key
    assert signature("Red Label Tea 500g").key == signature("Red Label Tea 0.5 kg").key


def test_different_size_is_different_product():
    assert signature("Tata Salt 1kg").key != signature("Tata Salt 500g").key
