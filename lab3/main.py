from flask import Flask, jsonify
import sqlite3
from contextlib import closing

DB = "lab3.db"
app = Flask(__name__)


def get_conn():
    return sqlite3.connect(DB)


def init_schema():
    with closing(get_conn()) as db:
        cur = db.cursor()
        cur.execute("""CREATE TABLE IF NOT EXISTS teachers(id INTEGER PRIMARY KEY, name TEXT)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS courses(id INTEGER PRIMARY KEY, teacher_id INT, title TEXT, price REAL)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS lessons(id INTEGER PRIMARY KEY, course_id INT, title TEXT, order_num INT)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS students(id INTEGER PRIMARY KEY, name TEXT)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS enrollments(id INTEGER PRIMARY KEY, course_id INT, student_id INT, enrolled_at TEXT, progress_pct INT, certificate_url TEXT)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS submissions(id INTEGER PRIMARY KEY, lesson_id INT, student_id INT, score INT)""")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_enroll_course ON enrollments(course_id)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_subm_student ON submissions(student_id)")

        # seed minimal data if not present
        cur.execute("INSERT OR IGNORE INTO teachers VALUES(1, 'Teacher A')")
        cur.execute("INSERT OR IGNORE INTO courses VALUES(1,1,'Go backend',100)")
        cur.execute("INSERT OR IGNORE INTO lessons VALUES(1,1,'Intro',1)")
        cur.execute("INSERT OR IGNORE INTO students VALUES(1,'Student A')")
        cur.execute("INSERT OR IGNORE INTO students VALUES(2,'Student B')")
        cur.execute("INSERT OR IGNORE INTO enrollments VALUES(1,1,1,'2026-01-01',100,'https://cert/1')")
        cur.execute("INSERT OR IGNORE INTO enrollments VALUES(2,1,2,'2026-01-02',70,'')")
        cur.execute("INSERT OR IGNORE INTO submissions VALUES(1,1,1,80)")
        cur.execute("INSERT OR IGNORE INTO submissions VALUES(2,1,2,60)")
        db.commit()


@app.route('/stats/course')
def course_stats():
    with closing(get_conn()) as db:
        cur = db.cursor()
        cur.execute("""SELECT COUNT(*), AVG(progress_pct), SUM(c.price)
            FROM enrollments e JOIN courses c ON c.id=e.course_id WHERE e.course_id=1""")
        row = cur.fetchone()
        cnt = row[0] if row else 0
        avg = row[1] if row else 0.0
        rev = row[2] if row else 0.0
        return jsonify({"students": cnt, "avg_progress": avg, "revenue": rev})


@app.route('/stats/top-teachers')
def top_teachers():
    with closing(get_conn()) as db:
        cur = db.cursor()
        cur.execute("""SELECT t.name, AVG(s.score) rating FROM teachers t
            JOIN courses c ON c.teacher_id=t.id
            JOIN lessons l ON l.course_id=c.id
            JOIN submissions s ON s.lesson_id=l.id
            GROUP BY t.id ORDER BY rating DESC LIMIT 10""")
        out = []
        for name, rating in cur.fetchall():
            out.append({"teacher": name, "rating": rating})
        return jsonify(out)


@app.route('/stats/raw-vs-query')
def raw_vs_sql():
    with closing(get_conn()) as db:
        cur = db.cursor()
        cur.execute("SELECT COUNT(*) FROM submissions WHERE score >= 60")
        passed = cur.fetchone()[0]
        return jsonify({"passed_submissions": passed})


if __name__ == '__main__':
    init_schema()
    app.run(port=8093)
