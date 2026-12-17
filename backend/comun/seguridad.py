"""Claves (PBKDF2-SHA256) y tokens de sesión."""
import base64
import hashlib
import hmac
import secrets

ITERACIONES = 200_000


def hash_clave(clave, sal=None):
    sal = sal or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac('sha256', clave.encode(), sal, ITERACIONES)
    return f'pbkdf2_sha256${ITERACIONES}${base64.b64encode(sal).decode()}${base64.b64encode(digest).decode()}'


def verificar_clave(clave, guardado):
    try:
        algoritmo, iteraciones, sal, digest = guardado.split('$')
    except ValueError:
        return False
    if algoritmo != 'pbkdf2_sha256':
        return False
    calculado = hashlib.pbkdf2_hmac('sha256', clave.encode(), base64.b64decode(sal), int(iteraciones))
    return hmac.compare_digest(calculado, base64.b64decode(digest))


def nuevo_token():
    """Devuelve (token para el navegador, hash que se guarda en la base)."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()
