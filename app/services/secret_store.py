from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from app.core.config import settings


def _fernet() -> Fernet:
    if not settings.credential_encryption_key:
        raise HTTPException(status_code=503, detail="Credential encryption is not configured")
    try:
        return Fernet(settings.credential_encryption_key.encode())
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Invalid credential encryption key") from exc


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt_secret(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken as exc:
        raise HTTPException(status_code=503, detail="Stored credential cannot be decrypted") from exc
