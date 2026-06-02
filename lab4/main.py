from flask import Flask, request, jsonify, make_response, g
from argon2 import PasswordHasher
import jwt
import secrets
import hashlib
import time

app = Flask(__name__)
ph = PasswordHasher()

access_secret = 'lab4-access-secret'
refresh_secret = 'lab4-refresh-secret'

users_by_email = {}
users_by_id = {}
tasks = {}
refresh_token_store = {}
user_refresh_hashes = {}

role_order = {'user': 1, 'manager': 2, 'admin': 3}


def rand_hex(n=8):
    return secrets.token_hex(n)


def hash_rt(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def token_claims(u, ttl, jti):
    now = int(time.time())
    return {
        'sub': u['id'],
        'email': u['email'],
        'role': u['role'],
        'iss': 'lab4',
        'iat': now,
        'exp': now + int(ttl),
        'jti': jti,
    }


def sign(claims, secret):
    return jwt.encode(claims, secret, algorithm='HS256')


def parse_token(token, secret):
    return jwt.decode(token, secret, algorithms=['HS256'])


def write_json(v, code=200):
    resp = make_response(jsonify(v), code)
    resp.headers['Content-Type'] = 'application/json'
    return resp


def auth_required(fn):
    def wrapper(*args, **kwargs):
        h = request.headers.get('Authorization', '')
        if not h.startswith('Bearer '):
            return write_json({'error': 'Не авторизован'}, 401)
        token = h[len('Bearer '):]
        try:
            claims = parse_token(token, access_secret)
        except jwt.ExpiredSignatureError:
            return write_json({'error': 'Срок действия токена истёк', 'code': 'TOKEN_EXPIRED'}, 401)
        except Exception:
            return write_json({'error': 'Не авторизован'}, 401)
        uid = claims.get('sub')
        u = users_by_id.get(uid)
        if not u or not u.get('active'):
            return write_json({'error': 'Не авторизован'}, 401)
        g.user = u
        return fn(*args, **kwargs)
    wrapper.__name__ = fn.__name__
    return wrapper


def require(min_role):
    def dec(fn):
        def wrapper(*args, **kwargs):
            if role_order.get(g.user.get('role', 'user'), 1) < role_order.get(min_role, 1):
                return write_json({'error': 'Доступ запрещён'}, 403)
            return fn(*args, **kwargs)
        wrapper.__name__ = fn.__name__
        return wrapper
    return dec


@app.route('/auth/register', methods=['POST'])
def register():
    data = request.get_json() or {}
    email = data.get('email')
    pwd = data.get('password')
    if email in users_by_email:
        return write_json({'error': 'Пользователь уже существует'}, 409)
    uid = rand_hex(8)
    salt = rand_hex(16)
    phash = ph.hash(pwd + salt)
    u = {'id': uid, 'email': email, 'role': 'user', 'active': True, 'salt': salt, 'passhash': phash}
    users_by_email[email] = u
    users_by_id[uid] = u
    user_refresh_hashes[uid] = set()
    return write_json({'id': uid, 'email': email, 'role': 'user'}, 201)


@app.route('/auth/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    email = data.get('email')
    pwd = data.get('password')
    u = users_by_email.get(email)
    if not u or not u.get('active'):
        return write_json({'error': 'Неверные учетные данные'}, 401)
    try:
        ph.verify(u['passhash'], pwd + u['salt'])
    except Exception:
        return write_json({'error': 'Неверные учетные данные'}, 401)
    at = sign(token_claims(u, 15*60, rand_hex(8)), access_secret)
    rt = sign(token_claims(u, 7*24*3600, rand_hex(8)), refresh_secret)
    h = hash_rt(rt)
    refresh_token_store[h] = u['id']
    user_refresh_hashes[u['id']].add(h)
    resp = write_json({'accessToken': at, 'refreshToken': rt}, 200)
    resp.set_cookie('refreshToken', rt, httponly=True, path='/auth/refresh')
    return resp


@app.route('/auth/refresh', methods=['POST'])
def refresh():
    rt = request.cookies.get('refreshToken')
    if not rt:
        return write_json({'error': 'Не авторизован'}, 401)
    try:
        claims = parse_token(rt, refresh_secret)
    except Exception:
        return write_json({'error': 'Не авторизован'}, 401)
    h = hash_rt(rt)
    uid = refresh_token_store.get(h)
    if not uid:
        # invalidate all
        sub = claims.get('sub')
        for hh in list(user_refresh_hashes.get(sub, set())):
            refresh_token_store.pop(hh, None)
        user_refresh_hashes[sub] = set()
        return write_json({'error': 'Не авторизован'}, 401)
    # rotate
    refresh_token_store.pop(h, None)
    user_refresh_hashes[uid].discard(h)
    u = users_by_id.get(uid)
    if not u or not u.get('active'):
        return write_json({'error': 'Не авторизован'}, 401)
    at = sign(token_claims(u, 15*60, rand_hex(8)), access_secret)
    rt_new = sign(token_claims(u, 7*24*3600, rand_hex(8)), refresh_secret)
    nh = hash_rt(rt_new)
    refresh_token_store[nh] = u['id']
    user_refresh_hashes[u['id']].add(nh)
    resp = write_json({'accessToken': at, 'refreshToken': rt_new}, 200)
    resp.set_cookie('refreshToken', rt_new, httponly=True, path='/auth/refresh')
    return resp


@app.route('/auth/logout', methods=['POST'])
def logout():
    rt = request.cookies.get('refreshToken')
    if rt:
        h = hash_rt(rt)
        uid = refresh_token_store.pop(h, None)
        if uid:
            user_refresh_hashes.get(uid, set()).discard(h)
    resp = write_json({'ok': True}, 200)
    resp.set_cookie('refreshToken', '', path='/auth/refresh', max_age=0)
    return resp


@app.route('/auth/me')
@auth_required
def me():
    u = g.user
    perms = ['task:create', 'task:read:own', 'task:update:own', 'task:delete:own']
    if u['role'] in ('manager', 'admin'):
        perms += ['task:read:any', 'task:status:any', 'users:read']
    if u['role'] == 'admin':
        perms += ['task:delete:any', 'users:role:update', 'users:deactivate']
    return write_json({'user': u, 'permissions': perms})


@app.route('/api/tasks', methods=['GET', 'POST'])
@auth_required
def tasks_root():
    uid = g.user['id']
    role = g.user['role']
    if request.method == 'POST':
        indata = request.get_json() or {}
        tid = rand_hex(8)
        task = {'id': tid, 'ownerId': uid, 'title': indata.get('title'), 'description': indata.get('description', ''), 'status': indata.get('status', 'new')}
        tasks[tid] = task
        return write_json(task, 201)
    out = []
    for t in tasks.values():
        if role_order.get(role, 1) >= role_order['manager'] or t['ownerId'] == uid:
            out.append(t)
    return write_json(out, 200)


@app.route('/api/tasks/<tid>', methods=['PATCH', 'DELETE', 'GET'])
@auth_required
def task_by_id(tid):
    role = g.user['role']
    uid = g.user['id']
    if tid.endswith('/status'):
        return write_json({'error': 'Не реализовано'}, 404)
    t = tasks.get(tid)
    if not t:
        return write_json({'error': 'Не найдено'}, 404)
    if role == 'user' and t['ownerId'] != uid:
        return write_json({'error': 'Не найдено'}, 404)
    if request.method == 'PATCH':
        data = request.get_json() or {}
        t.update({k: v for k, v in data.items() if k in ('title', 'description') and v})
        return write_json(t, 200)
    if request.method == 'DELETE':
        if role == 'admin' or t['ownerId'] == uid:
            tasks.pop(tid, None)
            return ('', 204)
        return write_json({'error': 'Доступ запрещён'}, 403)
    return write_json(t)


@app.route('/api/users', methods=['GET'])
@auth_required
def users_root():
    if role_order.get(g.user.get('role')) < role_order['manager']:
        return write_json({'error': 'Доступ запрещён'}, 403)
    return write_json(list(users_by_id.values()), 200)


@app.route('/api/users/<uid>/<action>', methods=['POST', 'PATCH'])
@auth_required
def user_ops(uid, action):
    if role_order.get(g.user.get('role')) < role_order['admin']:
        return write_json({'error': 'Доступ запрещён'}, 403)
    u = users_by_id.get(uid)
    if not u:
        return write_json({'error': 'Не найдено'}, 404)
    if action == 'role':
        data = request.get_json() or {}
        u['role'] = data.get('role', u['role'])
        # invalidate refresh tokens
        user_refresh_hashes[uid] = set()
        return write_json(u, 200)
    if action == 'deactivate':
        u['active'] = False
        user_refresh_hashes[uid] = set()
        return write_json(u, 200)
    return write_json({'error': 'Не найдено'}, 404)


if __name__ == '__main__':
    # seed admin and manager
    adm = {'id': 'admin-1', 'email': 'admin@local', 'role': 'admin', 'active': True, 'salt': rand_hex(16)}
    adm['passhash'] = ph.hash('admin123' + adm['salt'])
    mng = {'id': 'manager-1', 'email': 'manager@local', 'role': 'manager', 'active': True, 'salt': rand_hex(16)}
    mng['passhash'] = ph.hash('manager123' + mng['salt'])
    users_by_email[adm['email']] = adm
    users_by_id[adm['id']] = adm
    user_refresh_hashes[adm['id']] = set()
    users_by_email[mng['email']] = mng
    users_by_id[mng['id']] = mng
    user_refresh_hashes[mng['id']] = set()

    app.run(port=8094)
