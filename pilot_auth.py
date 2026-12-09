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
MAX_COMPANY_ID = 2**63 - 1
bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class VerifiedCaller:
    subject: str
    token: str = field(repr=False)
    workspace_company_id: int | None = None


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
            company_id = claims.get("workspace_company_id")
            if company_id is not None and (type(company_id) is not int or not 1 <= company_id <= MAX_COMPANY_ID):
                raise jwt.InvalidTokenError("Invalid workspace company ID")
            if claims["sub"].strip():
                return VerifiedCaller(claims["sub"], credentials.credentials, company_id)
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
    parser.add_argument("--company-id", type=int, help="Company ID from the selected supplier workspace")
    args = parser.parse_args()
    if args.company_id is not None and not 1 <= args.company_id <= MAX_COMPANY_ID:
        parser.error(f"--company-id must be between 1 and {MAX_COMPANY_ID}")
    now = datetime.now(timezone.utc)
    claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": args.subject, "iat": now, "exp": now + timedelta(hours=1)}
    if args.company_id is not None:
        claims["workspace_company_id"] = args.company_id
    print(jwt.encode(
        claims,
        signing_key(os.environ["EADP_AUTH_KEY_FILE"]),
        algorithm="HS256",
    ))
