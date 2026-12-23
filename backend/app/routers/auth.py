"""Login endpoints: /api/auth/login, /logout and /me.

Login checks the password and puts a signed token in an httpOnly cookie. After
that the browser sends the cookie automatically on every /api call.
"""

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import COOKIE_NAME, DUMMY_HASH, current_member, issue_token, verify_password
from app.config import get_settings
from app.db import get_db
from app.models import FamilyMember
from app.schemas import LoginOut, LoginRequest, MemberOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=LoginOut)
def login(body: LoginRequest, response: Response, db: Session = Depends(get_db)):
    """Check email + password, then set the session cookie."""
    # Emails are stored lower-cased, so login is case-insensitive.
    member = db.scalar(select(FamilyMember).where(FamilyMember.email == body.email.strip().lower()))
    # Always run one hash check, and give the same message for a wrong email or password.
    ok = verify_password(body.password, member.password_hash if member else DUMMY_HASH)
    if member is None or not ok:
        raise HTTPException(401, "Email or password is incorrect")

    settings = get_settings()
    token = issue_token(member.id)
    # httponly: JS can't read it. samesite=lax: not sent on other sites' POSTs (CSRF).
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=settings.session_days * 86400,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )
    return LoginOut(member=MemberOut.model_validate(member), token=token)


@router.post("/logout", status_code=204)
def logout(response: Response):
    """Delete the cookie in this browser. (The token itself is not revoked.)"""
    response.delete_cookie(COOKIE_NAME, path="/")
    response.status_code = 204
    return response


@router.get("/me", response_model=MemberOut)
def me(member: FamilyMember = Depends(current_member)):
    """Who is logged in. The app calls this on load to decide: login screen or Today."""
    return member
