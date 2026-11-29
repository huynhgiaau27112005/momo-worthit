"""Voucher Source, Shopee OAuth method (design §3.9). WAITING for a MoMo x Shopee partnership:
Shopee has no public buyer OAuth today. The demo uses a SIMULATED flow, always labelled
"Mô phỏng", and never draws anything that looks like a Shopee login page.

Design kept ready: authorization code + PKCE, voucher-read scope only, token encrypted at rest,
deleted on unlink or session expiry. No Shopee cookies or passwords, ever.
"""

import base64
import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from cryptography.fernet import Fernet

from app.voucher_source.base import Voucher

SCOPES = ["vouchers.read"]
SIMULATED_LABEL = "Mô phỏng"


@dataclass(frozen=True)
class OAuthStart:
    authorize_url: str
    state: str
    code_verifier: str  # kept server-side, keyed by state


def pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def start(session_id: str, redirect_uri: str) -> OAuthStart:
    """Build the authorize URL. Simulated: points back to our own callback with a fake code."""
    verifier, challenge = pkce_pair()
    state = f"{session_id}.{secrets.token_urlsafe(16)}"
    url = f"{redirect_uri}?code=simulated-{secrets.token_urlsafe(8)}&state={state}&code_challenge={challenge}"
    return OAuthStart(authorize_url=url, state=state, code_verifier=verifier)


class TokenCipher:
    def __init__(self, key: str | None) -> None:
        self._fernet = Fernet(key.encode() if key else Fernet.generate_key())

    def encrypt(self, token: str) -> str:
        return self._fernet.encrypt(token.encode()).decode()

    def decrypt(self, blob: str) -> str:
        return self._fernet.decrypt(blob.encode()).decode()


async def exchange_code(code: str, code_verifier: str) -> tuple[str, datetime]:
    """Swap the code for an access token. Simulated until the partnership exists."""
    if not code.startswith("simulated-"):
        raise NotImplementedError("Chưa có OAuth chính thức của Shopee")
    return f"sim-token-{secrets.token_urlsafe(16)}", datetime.now(UTC) + timedelta(hours=1)


async def load_wallet(access_token: str) -> list[Voucher]:
    """Read the user's voucher wallet. Simulated vouchers, clearly marked as such."""
    return [
        Voucher(
            id=f"oauth:sim:{i}",
            source="oauth",
            kind="discount",
            percent=pct,
            max_discount=cap,
            min_spend=min_spend,
            scope="platform",
            expires_at=datetime.now(UTC) + timedelta(days=3),
            confirmed=True,
        )
        for i, (pct, cap, min_spend) in enumerate([(10, 50_000, 200_000), (15, 30_000, 99_000)])
    ]
