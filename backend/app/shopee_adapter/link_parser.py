"""Extract `shop_id`, `item_id` from Shopee product links (design §3.11).

Supported shapes: `...-i.{shop_id}.{item_id}` and `/product/{shop_id}/{item_id}`.
"""

import re

from app.domain import ItemRef

_HOST = r"(?:https?://)?(?:www\.)?shopee\.vn"
_SLUG_RE = re.compile(_HOST + r"/[^\s?#]*-i\.(\d+)\.(\d+)")
_PRODUCT_RE = re.compile(_HOST + r"/product/(\d+)/(\d+)")


def parse_item_link(url: str) -> ItemRef | None:
    """Parse one URL; return None when it is not a Shopee product link."""
    return find_shopee_link(url.strip())


def find_shopee_link(text: str) -> ItemRef | None:
    """Find the first Shopee product link anywhere in a message."""
    for pattern in (_SLUG_RE, _PRODUCT_RE):
        m = pattern.search(text)
        if m:
            return ItemRef(shop_id=int(m.group(1)), item_id=int(m.group(2)))
    return None
