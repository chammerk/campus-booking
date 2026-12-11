
import hashlib
import json

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from models import IdempotencyKey


def fingerprint(payload):
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode()
    ).hexdigest()


def claim_key(db, user_id, key, payload):
    request_hash = fingerprint(payload)

    statement = (
        insert(IdempotencyKey)
        .values(
            user_id=user_id,
            key=key,
            request_hash=request_hash
        )
        .on_conflict_do_nothing(
            index_elements=[
                IdempotencyKey.user_id,
                IdempotencyKey.key
            ]
        )
        .returning(IdempotencyKey.id)
    )

    record_id = db.scalar(statement)

    if record_id is not None:
        return record_id, None

    existing = db.scalar(
        select(IdempotencyKey).where(
            IdempotencyKey.user_id == user_id,
            IdempotencyKey.key == key
        )
    )

    if existing.request_hash != request_hash:
        raise HTTPException(
            status_code=409,
            detail="Idempotency key already used for a different request"
        )

    return None, existing.response


def save_response(db, record_id, response, status_code):
    record = db.get(IdempotencyKey, record_id)
    record.response = response
    record.status_code = status_code
