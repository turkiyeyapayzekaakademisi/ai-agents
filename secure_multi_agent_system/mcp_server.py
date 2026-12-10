"""FastMCP 2.14: HTTP bearer authentication + sunucu tarafında tool RBAC."""
import json
from fastmcp import FastMCP
from fastmcp.server.auth import AccessToken, TokenVerifier
from fastmcp.server.dependencies import get_access_token
from fastmcp.server.middleware import Middleware
from fastmcp.exceptions import ToolError
from authentication import (read_json, identify, allowed_tools, authorize,
                            USERS_PATH, PERMISSIONS_PATH, CREDENTIALS_PATH)
from config import ROOT

class DemoTokenVerifier(TokenVerifier):
    async def verify_token(self, token: str):
        # Token hash'leri her istekte okunur: silme/yenileme anında etkili olur.
        user = identify(token, read_json(CREDENTIALS_PATH))
        if user is None or user not in read_json(USERS_PATH):
            print('[AUTHENTICATION] FAILED', flush=True)
            return None
        return AccessToken(token=token, client_id=user, scopes=['mcp:connect'])


def policy():
    return read_json(USERS_PATH), read_json(PERMISSIONS_PATH)


def authenticated_user():
    token = get_access_token()
    if token is None:
        raise ToolError('AUTHENTICATION FAILED')
    # Kimliği yeniden doğrula; LLM argümanlarından veya header user_id'den alma.
    user = identify(token.token, read_json(CREDENTIALS_PATH))
    if user is None or user != token.client_id:
        raise ToolError('AUTHENTICATION FAILED')
    return user


def require_tool(name):
    user = authenticated_user()
    users, permissions = policy()
    if not authorize(user, name, users, permissions):
        print(f'[AUTHORIZATION] ACCESS DENIED | user={user} | tool={name}', flush=True)
        raise ToolError('ACCESS DENIED')
    return user


class RBACMiddleware(Middleware):
    async def on_list_tools(self, context, call_next):
        user = authenticated_user()
        users, permissions = policy()
        allowed = allowed_tools(user, users, permissions)
        tools = await call_next(context)
        visible = [tool for tool in tools if tool.name in allowed]
        print(f'[DISCOVERY] user={user} | role={users.get(user, {}).get("role")} | tools={[t.name for t in visible]}', flush=True)
        return visible

    async def on_call_tool(self, context, call_next):
        name = context.message.name
        user = require_tool(name)  # Asıl tool çalışmadan önce zorunlu kontrol.
        print(f'[AUTHORIZATION] ACCESS GRANTED | user={user} | tool={name}', flush=True)
        return await call_next(context)


mcp = FastMCP('customer_support', auth=DemoTokenVerifier())
mcp.add_middleware(RBACMiddleware())


def load_faq(tool_name, filename):
    # İkinci kontrol: middleware dışında çağrılmaya karşı savunma.
    user = require_tool(tool_name)
    data = read_json(ROOT / 'data' / filename)
    print(f'[EXECUTION] SUCCESS | user={user} | tool={tool_name}', flush=True)
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
def technical_support_tool() -> str:
    """Demo şirketinin şifre, giriş ve teknik uygulama sorunları FAQ kayıtları."""
    return load_faq('technical_support_tool', 'technical_support.json')


@mcp.tool()
def non_technical_support_tool() -> str:
    """Demo şirketinin iade, ödeme, iptal ve destek saatleri FAQ kayıtları."""
    return load_faq('non_technical_support_tool', 'non_technical_support.json')


if __name__ == '__main__':
    if not CREDENTIALS_PATH.exists():
        raise SystemExit('Önce python authentication.py çalıştırın.')
    # Loopback, stateless HTTP: her istekte bearer doğrulanır; oturum paylaşılmaz.
    mcp.run(transport='http', host='127.0.0.1', port=8000, path='/mcp', stateless_http=True)
