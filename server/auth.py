from datetime import datetime, timedelta, timezone
from functools import wraps

import bcrypt
import jwt
from flask import request, jsonify, g

from . import config


def hash_pin(pin: str) -> str:
    return bcrypt.hashpw(pin.encode(), bcrypt.gensalt()).decode()


def verify_pin(pin: str, pin_hash: str) -> bool:
    if not pin_hash:
        return False
    try:
        return bcrypt.checkpw(pin.encode(), pin_hash.encode())
    except ValueError:
        return False


def issue_token(user: dict) -> str:
    payload = {
        'sub': user['id'],
        'role': user['role'],
        'workerId': user.get('workerId') or None,
        'name': user.get('name'),
        'exp': datetime.now(timezone.utc) + timedelta(hours=config.SESSION_TTL_HOURS),
        'iat': datetime.now(timezone.utc),
    }
    return jwt.encode(payload, config.JWT_SECRET, algorithm='HS256')


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, config.JWT_SECRET, algorithms=['HS256'])
    except jwt.PyJWTError:
        return None


def _extract_token() -> str | None:
    auth_header = request.headers.get('Authorization', '')
    if auth_header.startswith('Bearer '):
        return auth_header[len('Bearer '):]
    return request.cookies.get('session')


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        token = _extract_token()
        payload = decode_token(token) if token else None
        if not payload:
            return jsonify({'error': 'unauthorized'}), 401
        g.user = payload
        return fn(*args, **kwargs)
    return wrapper


def require_owner(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not getattr(g, 'user', None) or g.user.get('role') != 'owner':
            return jsonify({'error': 'forbidden — owner only'}), 403
        return fn(*args, **kwargs)
    return wrapper
