from flask import Flask, request, jsonify, make_response
import secrets
import re
import jwt
import time

app = Flask(__name__)
secret = 'lab5-secret'

users = {}
articles = {}
comments = {}

role_lvl = {'reader': 1, 'author': 2, 'editor': 3, 'admin': 4}
html_tag_re = re.compile(r'<(script|iframe|object|embed)[^>]*>.*?</(script|iframe|object|embed)>', re.I | re.S)


def gen_id():
    return secrets.token_hex(8)


def issue_token(user):
    cl = {'sub': user['id'], 'role': user['role'], 'email': user['email'], 'exp': int(time.time()) + 7200}
    return jwt.encode(cl, secret, algorithm='HS256')


def auth_required(fn):
    def wrapper(*a, **k):
        h = request.headers.get('Authorization', '')
        if not h.startswith('Bearer '):
            return ('не авторизован', 401)
        tok = h[len('Bearer '):]
        try:
            cl = jwt.decode(tok, secret, algorithms=['HS256'])
        except Exception:
            return ('не авторизован', 401)
        request.user = users.get(cl.get('sub'))
        return fn(*a, **k)
    wrapper.__name__ = fn.__name__
    return wrapper


def allow(min_role):
    def dec(fn):
        def wrapper(*a, **k):
            u = getattr(request, 'user', None)
            if not u or role_lvl.get(u.get('role', 'reader'), 1) < role_lvl[min_role]:
                return ('доступ запрещён', 403)
            return fn(*a, **k)
        wrapper.__name__ = fn.__name__
        return wrapper
    return dec


def sanitize_html(s):
    s = html_tag_re.sub('', s)
    s = s.replace('javascript:', '')
    # remove dangerous attributes
    s = re.sub(r'on\w+\s*=\s*"[^"]*"', '', s, flags=re.I)
    return s


@app.route('/auth/token', methods=['POST'])
def auth_token():
    data = request.get_json() or {}
    email = data.get('email')
    role = data.get('role', 'reader')
    uid = gen_id()
    u = {'id': uid, 'email': email, 'role': role}
    users[uid] = u
    tok = issue_token(u)
    return jsonify({'accessToken': tok, 'user': u})


@app.route('/api/articles', methods=['GET', 'POST'])
def api_articles():
    if request.method == 'GET':
        out = [a for a in articles.values() if a.get('status') == 'published']
        return jsonify(out)
    # POST
    h = request.headers.get('Authorization', '')
    if not h.startswith('Bearer '):
        return ('не авторизован', 401)
    tok = h[len('Bearer '):]
    try:
        cl = jwt.decode(tok, secret, algorithms=['HS256'])
    except Exception:
        return ('не авторизован', 401)
    uid = cl.get('sub')
    role = cl.get('role')
    if role_lvl.get(role, 1) < role_lvl['author']:
        return ('доступ запрещён', 403)
    data = request.get_json() or {}
    aid = gen_id()
    art = {'id': aid, 'authorId': uid, 'title': data.get('title'), 'body': sanitize_html(data.get('body', '')), 'status': 'draft'}
    articles[aid] = art
    return jsonify(art)


@app.route('/api/articles/<aid>/publish', methods=['PATCH'])
@auth_required
@allow('editor')
def publish_article(aid):
    a = articles.get(aid)
    if not a:
        return ('не найдено', 404)
    if a['authorId'] == request.user['id']:
        return ('запрещено: нельзя публиковать свою статью', 403)
    a['status'] = 'published'
    return jsonify(a)


@app.route('/api/articles/<aid>/comments', methods=['GET', 'POST'])
def comments_route(aid):
    if request.method == 'GET':
        out = [c for c in comments.values() if c['articleId'] == aid]
        return jsonify(out)
    # POST comment requires auth
    h = request.headers.get('Authorization', '')
    if not h.startswith('Bearer '):
        return ('не авторизован', 401)
    tok = h[len('Bearer '):]
    try:
        cl = jwt.decode(tok, secret, algorithms=['HS256'])
    except Exception:
        return ('не авторизован', 401)
    uid = cl.get('sub')
    a = articles.get(aid)
    if not a or a.get('status') != 'published':
        return ('не найдено', 404)
    data = request.get_json() or {}
    cid = gen_id()
    c = {'id': cid, 'articleId': aid, 'authorId': uid, 'body': sanitize_html(data.get('body', ''))}
    comments[cid] = c
    return jsonify(c)


@app.route('/api/articles/<aid>', methods=['PATCH', 'DELETE'])
def article_ops(aid):
    h = request.headers.get('Authorization', '')
    if not h.startswith('Bearer '):
        return ('не авторизован', 401)
    tok = h[len('Bearer '):]
    try:
        cl = jwt.decode(tok, secret, algorithms=['HS256'])
    except Exception:
        return ('не авторизован', 401)
    uid = cl.get('sub')
    role = cl.get('role')
    a = articles.get(aid)
    if not a:
        return ('не найдено', 404)
    if request.method == 'PATCH':
        if role_lvl.get(role, 1) < role_lvl['editor']:
            if not (a['authorId'] == uid and a.get('status') == 'draft'):
                return ('доступ запрещён', 403)
        data = request.get_json() or {}
        if data.get('title'):
            a['title'] = data['title']
        if data.get('body'):
            a['body'] = sanitize_html(data['body'])
        return jsonify(a)
    # DELETE
    if role == 'admin' or (a['authorId'] == uid and role_lvl.get(role, 1) >= role_lvl['author']):
        articles.pop(aid, None)
        return ('', 204)
    return ('доступ запрещён', 403)


@app.route('/api/comments/<cid>', methods=['DELETE'])
def delete_comment(cid):
    h = request.headers.get('Authorization', '')
    if not h.startswith('Bearer '):
        return ('не авторизован', 401)
    tok = h[len('Bearer '):]
    try:
        cl = jwt.decode(tok, secret, algorithms=['HS256'])
    except Exception:
        return ('не авторизован', 401)
    uid = cl.get('sub')
    role = cl.get('role')
    c = comments.get(cid)
    if not c:
        return ('не найдено', 404)
    if role_lvl.get(role, 1) >= role_lvl['editor'] or c['authorId'] == uid:
        comments.pop(cid, None)
        return ('', 204)
    return ('доступ запрещён', 403)


if __name__ == '__main__':
    app.run(port=8095)
