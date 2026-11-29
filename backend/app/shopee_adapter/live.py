"""How we get real data from Shopee. Returns RAW data only; normalization is `normalize.py`.

TODO(Bảo): pick the fetching method (public JSON endpoints, headless browser, or an
external service). Until then every `fetch_*` raises `ShopeeUnavailable`, which the guarded
layer treats like being blocked, so runs fall back to the demo snapshots.
Only this file changes; every other module sees `RawShopeeFetcher`.
Rules: public data only, no login, no user cookies (design §3.11, principle 7).
"""

from typing import Any, Protocol

import httpx

from app.shopee_adapter.base import ShopeeBlocked, ShopeeError, ShopeeUnavailable

RawItem = dict[str, Any]


class ShopeeTransient(ShopeeError):
    """Network hiccup or 5xx: worth retrying with backoff."""


class RawShopeeFetcher(Protocol):
    async def fetch_search(self, keyword: str, limit: int) -> list[RawItem]: ...
    async def fetch_item(self, shop_id: int, item_id: int) -> RawItem: ...
    async def fetch_shop(self, shop_id: int) -> RawItem: ...
    async def fetch_reviews(self, shop_id: int, item_id: int, limit: int) -> list[RawItem]: ...


class LiveShopeeFetcher:
    """Placeholder implementation over HTTP JSON. Endpoints are not settled yet."""

    def __init__(self, base_url: str, client: httpx.AsyncClient | None = None) -> None:
        self._client = client or httpx.AsyncClient(base_url=base_url, timeout=10.0)

    async def _get(self, path: str, params: dict[str, Any]) -> Any:
        try:
            resp = await self._client.get(path, params=params)
        except httpx.TransportError as exc:
            raise ShopeeTransient(str(exc)) from exc
        if resp.status_code in (403, 429):
            raise ShopeeBlocked(f"HTTP {resp.status_code}")
        if resp.status_code >= 500:
            raise ShopeeTransient(f"HTTP {resp.status_code}")
        resp.raise_for_status()
        if "text/html" in resp.headers.get("content-type", ""):
            raise ShopeeBlocked("verification page")  # got a captcha / verify page instead of JSON
        return resp.json()

    async def fetch_search(self, keyword: str, limit: int) -> list[RawItem]:
        raise ShopeeUnavailable("Chờ chốt cách lấy kết quả tìm kiếm Shopee")

    async def fetch_item(self, shop_id: int, item_id: int) -> RawItem:
        raise ShopeeUnavailable("Chờ chốt cách lấy chi tiết sản phẩm (kèm voucher shop)")

    async def fetch_shop(self, shop_id: int) -> RawItem:
        raise ShopeeUnavailable("Chờ chốt cách lấy thông tin shop")

    async def fetch_reviews(self, shop_id: int, item_id: int, limit: int) -> list[RawItem]:
        raise ShopeeUnavailable("Chờ chốt cách lấy bình luận")

    async def aclose(self) -> None:
        await self._client.aclose()
