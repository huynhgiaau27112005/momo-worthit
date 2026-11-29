import pytest

from app.shopee_adapter.link_parser import find_shopee_link, parse_item_link


@pytest.mark.parametrize(
    "url",
    [
        "https://shopee.vn/Tai-nghe-Bluetooth-X1-i.123456.987654321",
        "shopee.vn/Tai-nghe-i.123456.987654321?sp_atk=abc&xptdk=1",
        "https://shopee.vn/product/123456/987654321",
        "https://shopee.vn/product/123456/987654321/?smtt=0.0.9",
    ],
)
def test_parses_both_link_shapes(url: str) -> None:
    ref = parse_item_link(url)
    assert ref is not None
    assert (ref.shop_id, ref.item_id) == (123456, 987654321)


@pytest.mark.parametrize(
    "url",
    [
        "https://shopee.vn/search?keyword=tai%20nghe",
        "https://example.com/product/1/2",
        "https://shopee.vn/shop-name",
        "not a link",
    ],
)
def test_rejects_non_product_links(url: str) -> None:
    assert parse_item_link(url) is None


def test_finds_product_link_inside_a_message() -> None:
    text = "Cái này có đáng mua không https://shopee.vn/Noi-chien-i.11.22 giá hơi cao"
    ref = find_shopee_link(text)
    assert ref is not None
    assert (ref.shop_id, ref.item_id) == (11, 22)


def test_message_without_link_has_none() -> None:
    assert find_shopee_link("tai nghe bluetooth dưới 500k") is None
