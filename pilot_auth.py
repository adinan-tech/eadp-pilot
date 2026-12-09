import argparse
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


ISSUER = "eadp-pilot"
AUDIENCE = "eadp-pilot-api"
bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class VerifiedCaller:
    subject: str
    token: str = field(repr=False)


def signing_key(path: str) -> bytes:
    key = Path(path).read_bytes().strip()
    if len(key) < 32:
        raise ValueError("The pilot signing key must contain at least 32 bytes")
    return key


def authenticate(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> VerifiedCaller | None:
    key_file = os.environ.get("EADP_AUTH_KEY_FILE")
    if key_file is None:
        if "authorization" in request.headers:
            raise HTTPException(503, "Pilot authentication is unavailable")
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
                return VerifiedCaller(claims["sub"], credentials.credentials)
        except (jwt.InvalidTokenError, TypeError):
            pass

    raise HTTPException(401, "A valid user token is required", headers={"WWW-Authenticate": "Bearer"})


PilotCaller = Annotated[VerifiedCaller | None, Depends(authenticate)]


def require_identity(caller: PilotCaller) -> str | None:
    return caller.subject if caller is not None else None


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
