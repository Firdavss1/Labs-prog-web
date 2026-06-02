from flask import Flask, jsonify, g
import sqlite3
import time

DB_PATH = "lab2.db"

app = Flask(__name__)


def get_db():
    db = getattr(g, "db", None)
    if db is None:
        db = sqlite3.connect(DB_PATH)
        db.row_factory = sqlite3.Row
        g.db = db
    return db


def close_db(e=None):
    db = getattr(g, "db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    cur = db.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS purchases(id INTEGER PRIMARY KEY, customer_id INT, genre TEXT, artist TEXT, track TEXT, purchased_at TEXT)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS recommended_playlists(id INTEGER PRIMARY KEY, customer_id INT, track TEXT, reason TEXT, created_at TEXT)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS audit_log(id INTEGER PRIMARY KEY, operation TEXT, table_name TEXT, details TEXT, created_at TEXT)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS query_performance(id INTEGER PRIMARY KEY, query_name TEXT UNIQUE, avg_ms REAL, min_ms REAL, max_ms REAL, calls INT, updated_at TEXT)""")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_purchase_customer ON purchases(customer_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_purchase_genre ON purchases(genre)")
    db.commit()

    # seed
    cur.execute("DELETE FROM purchases")
    seed = [
        (1, "Rock", "A", "T1"),
        (1, "Pop", "B", "T2"),
        (2, "Rock", "A", "T3"),
        (2, "Jazz", "C", "T4"),
        (3, "Rock", "A", "T5"),
        (3, "Pop", "B", "T6"),
    ]
    for s in seed:
        cur.execute("INSERT INTO purchases(customer_id,genre,artist,track,purchased_at) VALUES(?,?,?,?,datetime('now'))", s)
    db.commit()


def timed(name):
    def deco(fn):
        def wrapper(*args, **kwargs):
            t0 = time.time()
            res = fn(*args, **kwargs)
            ms = (time.time() - t0) * 1000.0
            db = get_db()
            cur = db.cursor()
            cur.execute("SELECT avg_ms,min_ms,max_ms,calls FROM query_performance WHERE query_name=?", (name,))
            row = cur.fetchone()
            if row:
                avg, mn, mx, calls = row[0], row[1], row[2], row[3]
                calls += 1
                avg = ((avg * (calls - 1)) + ms) / calls
                mn = min(mn, ms)
                mx = max(mx, ms)
                cur.execute("UPDATE query_performance SET avg_ms=?,min_ms=?,max_ms=?,calls=?,updated_at=datetime('now') WHERE query_name=?", (avg, mn, mx, calls, name))
            else:
                cur.execute("INSERT INTO query_performance(query_name,avg_ms,min_ms,max_ms,calls,updated_at) VALUES(?,?,?,?,?,datetime('now'))", (name, ms, ms, ms, 1))
            db.commit()
            return res
        return wrapper
    return deco


@timed("recommend_by_history")
def recommend_by_history(customer_id: int, limit: int):
    db = get_db()
    cur = db.cursor()
    q = """SELECT track, COUNT(*) c
        FROM purchases
        WHERE genre IN (SELECT genre FROM purchases WHERE customer_id=?)
        AND track NOT IN (SELECT track FROM purchases WHERE customer_id=?)
        GROUP BY track ORDER BY c DESC LIMIT ?"""
    cur.execute(q, (customer_id, customer_id, limit))
    return [dict(track=row[0], score=row[1]) for row in cur.fetchall()]


@timed("similar_customers")
def similar_customers(customer_id: int, limit: int):
    db = get_db()
    cur = db.cursor()
    q = """SELECT p2.customer_id, COUNT(DISTINCT p1.genre) sim
        FROM purchases p1
        JOIN purchases p2 ON p1.genre=p2.genre
        WHERE p1.customer_id=? AND p2.customer_id<>?
        GROUP BY p2.customer_id ORDER BY sim DESC LIMIT ?"""
    cur.execute(q, (customer_id, customer_id, limit))
    return [dict(customer_id=row[0], similarity=row[1]) for row in cur.fetchall()]


@timed("collaborative")
def collaborative(customer_id: int, limit: int):
    db = get_db()
    cur = db.cursor()
    q = """SELECT p2.track, COUNT(*) pop
        FROM purchases p1
        JOIN purchases p2 ON p1.genre=p2.genre AND p1.customer_id<>p2.customer_id
        WHERE p1.customer_id=?
        AND p2.track NOT IN (SELECT track FROM purchases WHERE customer_id=?)
        GROUP BY p2.track ORDER BY pop DESC LIMIT ?"""
    cur.execute(q, (customer_id, customer_id, limit))
    return [dict(track=row[0], popularity=row[1]) for row in cur.fetchall()]


@app.route('/recommend/history')
def recommend_history():
    res = recommend_by_history(1, 10)
    return jsonify(res)


@app.route('/recommend/similar')
def recommend_similar():
    res = similar_customers(1, 5)
    return jsonify(res)


@app.route('/recommend/collab')
def recommend_collab():
    res = collaborative(1, 10)
    return jsonify(res)


@app.route('/playlist/generate')
def generate_playlist():
    db = get_db()
    recs = collaborative(1, 20)
    cur = db.cursor()
    for rec in recs:
        cur.execute("INSERT INTO recommended_playlists(customer_id,track,reason,created_at) VALUES(?,?,?,datetime('now'))", (1, rec['track'], 'collaborative'))
    cur.execute("INSERT INTO audit_log(operation,table_name,details,created_at) VALUES(?,?,?,datetime('now'))", ('INSERT', 'recommended_playlists', 'playlist generated'))
    db.commit()
    return jsonify({"playlist": recs, "count": len(recs)})


@app.route('/dashboard')
def dashboard():
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT COUNT(*) FROM recommended_playlists")
    total = cur.fetchone()[0]
    cur.execute("SELECT track, COUNT(*) c FROM recommended_playlists GROUP BY track ORDER BY c DESC LIMIT 10")
    top = [dict(track=row[0], count=row[1]) for row in cur.fetchall()]
    return jsonify({"generated_playlists": total, "top_tracks": top})


@app.route('/perf')
def perf():
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT query_name,avg_ms,min_ms,max_ms,calls FROM query_performance ORDER BY avg_ms DESC")
    out = [dict(query=row[0], avg_ms=row[1], min_ms=row[2], max_ms=row[3], calls=row[4]) for row in cur.fetchall()]
    return jsonify(out)


if __name__ == '__main__':
    with app.app_context():
        init_db()
    try:
        app.run(port=8092)
    finally:
        close_db()
