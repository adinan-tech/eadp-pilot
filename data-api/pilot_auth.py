import argparse
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


ISSUER = "eadp-pilot"
AUDIENCE = "eadp-pilot-api"
bearer = HTTPBearer(auto_error=False)


def signing_key(path: str) -> bytes:
    key = Path(path).read_bytes().strip()
    if len(key) < 32:
        raise ValueError("The pilot signing key must contain at least 32 bytes")
    return key


def require_identity(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> str | None:
    key_file = os.environ.get("EADP_AUTH_KEY_FILE")
    if key_file is None:
        # The original loopback-only demo can still serve its sample REST reads.
        return None

    try:
        key = signing_key(key_file)
    except (OSError, ValueError):
        raise HTTPException(503, "Pilot authentication is unavailable") from None

    if credentials is not None and len(credentials.credentials) <= 4096:
        try:
            claims = jwt.decode(
                credentials.credentials,
                key,
                algorithms=["HS256"],
                issuer=ISSUER,
                audience=AUDIENCE,
                options={"require": ["iss", "aud", "sub", "exp"]},
            )
            if claims["sub"].strip():
                return claims["sub"]
        except (jwt.InvalidTokenError, TypeError):
            pass

    raise HTTPException(401, "A valid user token is required", headers={"WWW-Authenticate": "Bearer"})


PilotIdentity = Annotated[str | None, Depends(require_identity)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Issue a short-lived token for a pilot user")
    parser.add_argument("subject", choices=["user_acme", "user_globex"])
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    print(jwt.encode(
        {"iss": ISSUER, "aud": AUDIENCE, "sub": args.subject, "iat": now, "exp": now + timedelta(hours=1)},
        signing_key(os.environ["EADP_AUTH_KEY_FILE"]),
        algorithm="HS256",
    ))
