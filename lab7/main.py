from flask import Flask, request, jsonify, Response
import redis
import json
import threading
import time
import secrets
import os
from typing import Dict, List

app = Flask(__name__)
ctx = None
redis_url = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')
r = redis.from_url(redis_url)


def rid():
    return secrets.token_hex(12)


def create_session(data: Dict) -> Dict:
    uid = data.get('userId') or rid()
    role = data.get('role') or 'user'
    sid = rid() + rid()
    key = f'session:{sid}'
    fields = {'userId': uid, 'email': data.get('email', ''), 'role': role, 'loginAt': time.time(), 'loginIp': request.remote_addr, 'userAgent': request.user_agent.string, 'lastActivity': time.time()}
    r.hset(key, mapping={k: json.dumps(v) for k, v in fields.items()})
    r.expire(key, 2 * 3600)
    return {'sessionId': sid, 'userId': uid}


def touch_session(func):
    def wrapper(*a, **kw):
        c = request.cookies.get('sessionId')
        if not c:
            return ('не авторизован', 401)
        key = f'session:{c}'
        if not r.exists(key):
            return ('не авторизован', 401)
        r.hset(key, 'lastActivity', json.dumps(time.time()))
        r.expire(key, 2 * 3600)
        request.session_key = key
        return func(*a, **kw)
    wrapper.__name__ = func.__name__
    return wrapper


@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    return jsonify(create_session(data))


@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json() or {}
    return jsonify(create_session(data))


@app.route('/api/auth/me')
@touch_session
def me():
    vals = r.hgetall(request.session_key)
    decoded = {k.decode(): json.loads(v) for k, v in vals.items()}
    return jsonify(decoded)


@app.route('/api/auth/logout', methods=['POST'])
@touch_session
def logout():
    r.delete(request.session_key)
    return ('', 204)


@app.route('/api/auth/sessions')
@touch_session
def sessions():
    curr = request.session_key
    me = r.hget(curr, 'userId')
    out = []
    cursor = 0
    while True:
        cursor, keys = r.scan(cursor=cursor, match='session:*', count=100)
        for k in keys:
            v = r.hgetall(k)
            if v.get(b'userId') == me:
                out.append({ 'key': k.decode(), 'data': {kk.decode(): json.loads(vv) for kk, vv in v.items()} })
        if cursor == 0:
            break
    return jsonify(out)


clients: Dict[str, List] = {}
clients_lock = threading.Lock()


def redis_listener():
    pub = r.pubsub()
    pub.psubscribe('notifications:*', 'notifications:global')
    for message in pub.listen():
        if message['type'] in ('pmessage', 'message'):
            channel = message.get('channel').decode() if isinstance(message.get('channel'), bytes) else message.get('channel')
            payload = message.get('data')
            if isinstance(payload, bytes):
                payload = payload.decode()
            # broadcast to connected SSE clients
            with clients_lock:
                if channel == 'notifications:global':
                    for arr in clients.values():
                        for q in arr:
                            q.put(payload)
                elif channel.startswith('notifications:'):
                    uid = channel.split(':', 1)[1]
                    for q in clients.get(uid, []):
                        q.put(payload)


@app.route('/api/notifications/stream/<uid>')
def stream_notifications(uid):
    def gen():
        q = queue.Queue()
        with clients_lock:
            clients.setdefault(uid, []).append(q)
        try:
            while True:
                msg = q.get()
                yield f'event: notification\ndata: {msg}\n\n'
        finally:
            with clients_lock:
                clients[uid].remove(q)
    return Response(gen(), mimetype='text/event-stream')


@app.route('/api/notifications/send', methods=['POST'])
def send_notif():
    data = request.get_json() or {}
    ch = 'notifications:global' if not data.get('userId') else f"notifications:{data.get('userId')}"
    payload = json.dumps({'type': data.get('type', 'info'), 'message': data.get('message'), 'timestamp': time.time()})
    r.publish(ch, payload)
    return ('', 204)


@app.route('/api/notifications/broadcast', methods=['POST'])
def broadcast():
    data = request.get_json() or {}
    payload = json.dumps({'type': 'broadcast', 'message': data.get('message'), 'timestamp': time.time()})
    r.publish('notifications:global', payload)
    return ('', 204)


@app.route('/api/scores', methods=['POST'])
def post_score():
    data = request.get_json() or {}
    uid = data.get('UserID')
    username = data.get('Username')
    score = float(data.get('Score', 0))
    if not uid:
        return ('требуется userId', 400)
    r.hset(f'player:{uid}', 'username', username)
    r.zadd('leaderboard:global', {uid: score})
    week = time.strftime('%Y-%m')
    r.zadd(f'leaderboard:week:{week}', {uid: score})
    r.expire(f'leaderboard:week:{week}', 8 * 24 * 3600)
    r.xadd('events:game', {'userId': uid, 'event': 'score_updated', 'data': str(score), 'timestamp': time.time()})
    rank = r.zrevrank('leaderboard:global', uid) or 0
    return jsonify({'rank': rank + 1})


@app.route('/api/scores/increment', methods=['POST'])
def incr_score():
    data = request.get_json() or {}
    uid = data.get('UserID')
    delta = float(data.get('Delta', 0))
    new_score = r.zincrby('leaderboard:global', delta, uid)
    if new_score < 0:
        r.zadd('leaderboard:global', {uid: 0})
        new_score = 0
    r.xadd('events:game', {'userId': uid, 'event': 'score_updated', 'data': str(new_score), 'timestamp': time.time()})
    return jsonify({'score': new_score})


@app.route('/api/leaderboard')
def get_leaderboard():
    top = 9
    vals = r.zrevrange('leaderboard:global', 0, top, withscores=True)
    out = []
    for i, (member, score) in enumerate(vals):
        uid = member.decode() if isinstance(member, bytes) else member
        uname = r.hget(f'player:{uid}', 'username')
        uname = uname.decode() if uname else ''
        out.append({'rank': i + 1, 'userId': uid, 'username': uname, 'score': score})
    return jsonify(out)


@app.route('/api/achievements/enqueue', methods=['POST'])
def enqueue_achievement():
    data = request.get_json() or {}
    data['id'] = rid()
    data['attempts'] = 0
    data['createdAt'] = time.time()
    b = json.dumps(data)
    r.lpush('queue:achievements', b)
    return ('', 202)


@app.route('/api/achievements/stats')
def queue_stats():
    q = r.llen('queue:achievements')
    p = r.llen('queue:achievements:processing')
    f = r.llen('queue:achievements:failed')
    d = r.llen('queue:achievements:dlq')
    proc = r.get('stats:achievements:processed') or b'0'
    dlq = r.lrange('queue:achievements:dlq', 0, -1)
    dlq = [x.decode() for x in dlq]
    return jsonify({'queue': q, 'processing': p, 'failed': f, 'dlq_count': d, 'processed': int(proc), 'dlq': dlq})


def worker():
    while True:
        item = r.brpoplpush('queue:achievements', 'queue:achievements:processing', timeout=2)
        if not item:
            continue
        payload = json.loads(item)
        time.sleep(0.1)
        # simulate 20% failure
        import random
        if random.randint(0, 99) < 20:
            attempts = payload.get('attempts', 0) + 1
            payload['attempts'] = attempts
            r.lrem('queue:achievements:processing', 1, item)
            b = json.dumps(payload)
            if attempts >= 3:
                r.lpush('queue:achievements:dlq', b)
            else:
                r.lpush('queue:achievements', b)
            continue
        r.lrem('queue:achievements:processing', 1, item)
        r.incr('stats:achievements:processed')
        r.xadd('events:game', {'userId': payload.get('userId', ''), 'event': 'achievement_earned', 'data': json.dumps(payload), 'timestamp': time.time()})


@app.route('/api/events')
def events():
    res = r.xrevrange('events:game', '+', '-', count=20)
    out = []
    for id, vals in res:
        out.append({ 'id': id.decode() if isinstance(id, bytes) else id, 'data': {k.decode(): v.decode() for k, v in vals.items()} })
    return jsonify(out)


if __name__ == '__main__':
    import queue
    t = threading.Thread(target=redis_listener, daemon=True)
    t.start()
    w = threading.Thread(target=worker, daemon=True)
    w.start()
    app.run(port=8097)
