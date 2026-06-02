from flask import Flask, request, jsonify, make_response, send_from_directory
import sqlite3
import secrets
import hashlib
import time
import os
import re
import io
import requests
from contextlib import closing

DB = 'lab6.db'
UPLOAD_DIR = 'uploads'
app = Flask(__name__)

session_store = {}  # sid -> username
review_rate = {}  # ip -> [timestamps]
tag_re = re.compile(r'</?([a-zA-Z0-9]+)(\s+[^>]*)?>')


def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with closing(get_db()) as db:
        cur = db.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, name TEXT)")
        cur.execute("CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY, product_id INT, author TEXT, body TEXT)")
        cur.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, password_hash TEXT, role TEXT)")
        cur.execute("CREATE TABLE IF NOT EXISTS articles(id INTEGER PRIMARY KEY, title TEXT, content TEXT, author TEXT, status TEXT)")
        cur.execute("CREATE TABLE IF NOT EXISTS comments(id INTEGER PRIMARY KEY, article_id INT, author TEXT, body TEXT)")
        db.commit()
        # seed
        cur.execute("INSERT OR IGNORE INTO products VALUES(1,'Laptop')")
        cur.execute("INSERT OR IGNORE INTO users VALUES(1,'admin','%s','admin')" % hashlib.sha256(b'admin123').hexdigest())
        cur.execute("INSERT OR IGNORE INTO users VALUES(2,'alice','%s','user')" % hashlib.sha256(b'alice123').hexdigest())
        db.commit()


def sanitize_review_html(s: str) -> str:
    if len(s) > 2000:
        s = s[:2000]
    allowed = {'b', 'i', 'em', 'strong', 'a'}
    def repl(m):
        tag = m.group(1).lower()
        if tag in allowed:
            return m.group(0)
        return ''
    out = tag_re.sub(repl, s)
    out = out.replace('<script', '')
    return out


def require_session(fn):
    def wrapper(*a, **k):
        sid = request.cookies.get('sessionId')
        if not sid or sid not in session_store:
            return ('не авторизован', 401)
        request.user = session_store[sid]
        return fn(*a, **k)
    wrapper.__name__ = fn.__name__
    return wrapper


def verify_csrf(fn):
    def wrapper(*a, **k):
        if request.method == 'GET':
            return fn(*a, **k)
        cookie = request.cookies.get('csrf-token')
        head = request.headers.get('X-CSRF-Token')
        if not cookie or not head or cookie != head:
            return ('доступ запрещён', 403)
        return fn(*a, **k)
    wrapper.__name__ = fn.__name__
    return wrapper


@app.route('/task2/api/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    username = data.get('username')
    password = data.get('password')
    with closing(get_db()) as db:
        cur = db.cursor()
        cur.execute('SELECT username FROM users WHERE username=? AND password_hash=?', (username, hashlib.sha256(password.encode()).hexdigest()))
        row = cur.fetchone()
        if not row:
            return ('неверный логин или пароль', 401)
    sid = secrets.token_hex(16)
    session_store[sid] = username
    resp = make_response(jsonify({'ok': True}))
    resp.set_cookie('sessionId', sid, httponly=True, path='/', samesite='Strict')
    return resp


@app.route('/task2/api/logout', methods=['POST'])
def logout():
    sid = request.cookies.get('sessionId')
    if sid:
        session_store.pop(sid, None)
    resp = make_response(jsonify({'ok': True}))
    resp.set_cookie('sessionId', '', max_age=0, path='/')
    return resp


@app.route('/task2/api/products', methods=['GET'])
@verify_csrf
def products():
    # set csrf token cookie for clients
    token = secrets.token_hex(16)
    resp = make_response()
    resp.set_cookie('csrf-token', token, httponly=False, path='/', samesite='Strict')
    with closing(get_db()) as db:
        cur = db.cursor()
        cur.execute('SELECT id,name FROM products')
        out = [{'id': r[0], 'name': r[1]} for r in cur.fetchall()]
    resp.response = jsonify(out).response
    return resp


@app.route('/task2/api/products/<int:pid>/reviews', methods=['GET', 'POST'])
@verify_csrf
def product_reviews(pid):
    if request.method == 'GET':
        with closing(get_db()) as db:
            cur = db.cursor()
            cur.execute('SELECT id,author,body FROM reviews WHERE product_id=?', (pid,))
            out = [{'id': r[0], 'author': r[1], 'body': r[2]} for r in cur.fetchall()]
        return jsonify(out)
    # POST with rate limit by IP
    ip = request.remote_addr.split(':')[0]
    now = time.time()
    arr = [t for t in review_rate.get(ip, []) if now - t < 60]
    if len(arr) >= 3:
        review_rate[ip] = arr
        return ('слишком много запросов', 429)
    arr.append(now)
    review_rate[ip] = arr
    data = request.get_json() or {}
    clean = sanitize_review_html(data.get('body', ''))
    user = request.cookies.get('sessionId') and session_store.get(request.cookies.get('sessionId'), 'anonymous')
    with closing(get_db()) as db:
        cur = db.cursor()
        cur.execute('INSERT INTO reviews(product_id,author,body) VALUES(?,?,?)', (pid, user, clean))
        db.commit()
    return jsonify({'ok': True}), 201


@app.route('/task2/api/reviews/<int:rid>', methods=['DELETE'])
@require_session
def review_delete(rid):
    user = request.user
    with closing(get_db()) as db:
        cur = db.cursor()
        cur.execute('SELECT role FROM users WHERE username=?', (user,))
        row = cur.fetchone()
        role = row[0] if row else 'user'
        if role != 'admin':
            return ('доступ запрещён', 403)
        cur.execute('DELETE FROM reviews WHERE id=?', (rid,))
        db.commit()
    return ('', 204)


# task3 endpoints
@app.route('/task3/login', methods=['POST'])
def t3login():
    return login()


@app.route('/task3/articles/<int:aid>', methods=['GET'])
@require_session
def t3_get_article(aid):
    with closing(get_db()) as db:
        cur = db.cursor()
        cur.execute('SELECT id,title,content,author,status FROM articles WHERE id=?', (aid,))
        row = cur.fetchone()
        if not row:
            return ('не найдено', 404)
        return jsonify({'id': row[0], 'title': row[1], 'content': row[2], 'author': row[3], 'status': row[4]})


@app.route('/task3/articles/<int:aid>/comments', methods=['GET', 'POST'])
@require_session
def t3_comment(aid):
    if request.method == 'POST':
        data = request.get_json() or {}
        clean = sanitize_review_html(data.get('body', ''))
        user = request.user
        with closing(get_db()) as db:
            cur = db.cursor()
            cur.execute('INSERT INTO comments(article_id,author,body) VALUES(?,?,?)', (aid, user, clean))
            db.commit()
        return jsonify({'ok': True}), 201
    with closing(get_db()) as db:
        cur = db.cursor()
        cur.execute('SELECT id,author,body FROM comments WHERE article_id=?', (aid,))
        out = [{'id': r[0], 'author': r[1], 'body': r[2]} for r in cur.fetchall()]
    return jsonify(out)


@app.route('/task3/upload', methods=['POST'])
@require_session
def t3_upload():
    if 'file' not in request.files:
        return ('требуется файл', 400)
    f = request.files['file']
    fn = f.filename or ''
    ext = os.path.splitext(fn)[1].lower()
    if ext not in ('.jpg', '.jpeg', '.png', '.gif'):
        return ('недопустимое расширение', 400)
    buf = f.read(512)
    f.seek(0)
    import imghdr
    kind = imghdr.what(None, h=buf)
    if kind not in ('jpeg', 'png', 'gif'):
        return ('недопустимый mime', 400)
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    name = secrets.token_hex(16) + ext
    path = os.path.join(UPLOAD_DIR, name)
    f.save(path)
    resp = jsonify({'path': '/uploads/' + name})
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    return resp


@app.route('/uploads/<path:name>')
def uploaded_file(name):
    return send_from_directory(UPLOAD_DIR, name)


def private_ip(host: str) -> bool:
    try:
        import socket
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            addr = info[4][0]
            if addr.startswith('127.') or addr.startswith('10.') or addr.startswith('192.168.') or addr.startswith('172.'):
                return True
    except Exception:
        return True
    return False


@app.route('/task3/preview')
@require_session
def t3_preview():
    raw = request.args.get('url', '')
    try:
        u = requests.utils.urlparse(raw)
    except Exception:
        return ('плохой URL', 400)
    if u.scheme != 'https':
        return ('URL не разрешён', 400)
    wl = {'example.com', 'www.example.com'}
    if u.hostname not in wl or private_ip(u.hostname):
        return ('URL не разрешён', 400)
    try:
        r = requests.get(raw, timeout=5)
        r.raise_for_status()
    except Exception:
        return ('не удалось получить превью', 400)
    return (r.content[:2048], 200)


@app.route('/task3/articles/<int:aid>/publish', methods=['POST'])
@require_session
def t3_publish(aid):
    user = request.user
    with closing(get_db()) as db:
        cur = db.cursor()
        cur.execute('SELECT role FROM users WHERE username=?', (user,))
        row = cur.fetchone()
        role = row[0] if row else 'user'
        if role != 'admin':
            return ('доступ запрещён', 403)
        cur.execute("UPDATE articles SET status='published' WHERE id=?", (aid,))
        db.commit()
    return jsonify({'ok': True})


if __name__ == '__main__':
    init_db()
    app.run(port=8096)
