"""Sunucu tarafı demo RBAC ve token doğrulama. LLM bu dosyayı okumaz."""
import hashlib
import hmac
import json
import secrets
from pathlib import Path
from config import ROOT

USERS_PATH = ROOT / 'data' / 'users.json'
PERMISSIONS_PATH = ROOT / 'data' / 'permissions.json'
CREDENTIALS_PATH = ROOT / 'server_private' / 'token_hashes.json'

def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def token_digest(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()

def identify(token, hashes):
    """Sadece doğrulanmış token ile kimlik belirle; user_id parametresine güvenme."""
    if not token or len(token) > 512:
        return None
    digest = token_digest(token)
    for user, expected in hashes.items():
        if hmac.compare_digest(digest, expected):
            return user
    return None

def allowed_tools(user, users, permissions):
    role = users.get(user, {}).get('role')
    return set(permissions.get(role, [])) if role else set()

def authorize(user, tool, users, permissions):
    return tool in allowed_tools(user, users, permissions)

def provision():
    """Yalnızca demo yöneticisi çalıştırır. Önceki token'ları ezmez."""
    CREDENTIALS_PATH.parent.mkdir(mode=0o700, exist_ok=True)
    tokens = {user: secrets.token_urlsafe(32) for user in read_json(USERS_PATH)}
    with CREDENTIALS_PATH.open('x', encoding='utf-8') as file:
        json.dump({u: token_digest(t) for u, t in tokens.items()}, file, indent=2)
    CREDENTIALS_PATH.chmod(0o600)
    print('DEMO YÖNETİCİSİ: Tokenları ilgili kullanıcıya ayrı ayrı iletin; tekrar gösterilmez.')
    for user, token in tokens.items():
        print(f'{user}: {token}')

if __name__ == '__main__':
    try:
        provision()
    except FileExistsError:
        print('Tokenlar zaten oluşturulmuş. Yenilemek için sunucuyu durdurup server_private/token_hashes.json dosyasını yönetici olarak silin.')
