import requests
import sys
from typing import Any, Dict, List


JSONPLACE = "https://jsonplaceholder.typicode.com"
HTTPBIN = "https://httpbin.org"


def must_json(method: str, url: str, body: Any = None, timeout: int = 10):
    headers = {}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = body
    resp = requests.request(method, url, json=data, headers=headers, timeout=timeout)
    resp.raise_for_status()
    if resp.content:
        return resp.json()
    return None


def stars(rate: float) -> int:
    if rate <= 20:
        return 1
    if rate <= 40:
        return 2
    if rate <= 60:
        return 3
    if rate <= 80:
        return 4
    return 5


def analyzer_task() -> None:
    users = must_json("GET", f"{JSONPLACE}/users")
    stats = []
    for u in users:
        todos = must_json("GET", f"{JSONPLACE}/todos", params := None) if False else must_json("GET", f"{JSONPLACE}/todos?userId={u['id']}")
        done = sum(1 for t in todos if t.get("completed"))
        total = len(todos)
        rate = (done * 100.0 / total) if total > 0 else 0.0
        stats.append({"userId": u["id"], "name": u["name"], "total": total, "done": done, "rate": rate, "stars": stars(rate)})

    stats.sort(key=lambda s: s["rate"], reverse=True)
    print("=== ОТЧЁТ ПО АКТИВНОСТИ ПОЛЬЗОВАТЕЛЕЙ ===")
    print("ID | Имя                  | Всего | Готово | Процент | Продуктивность")
    for s in stats:
        stars_str = "★" * s["stars"] + "☆" * (5 - s["stars"]) 
        print(f"{s['userId']:2d} | {s['name']:<20s} | {s['total']:5d} | {s['done']:4d} | {s['rate']:5.1f}% | {stars_str}")

    most = stats[0]
    least = stats[-1]
    print(f"Самый продуктивный: {most['name']} ({most['rate']:.1f}%)")
    print(f"Наименее продуктивный: {least['name']} ({least['rate']:.1f}%)")

    payload = {"userId": least["userId"], "title": "Улучшить продуктивность!", "completed": False}
    created = must_json("POST", f"{JSONPLACE}/todos", body=payload)
    print("Создано мотивационное задание:", created.get("title"))


def check(ok: bool, label: str) -> None:
    if not ok:
        raise RuntimeError(f"тест не пройден: {label}")
    print("[OK]", label)


def inspector_task() -> None:
    print("=== HTTP ИНСПЕКТОР ===")
    s = requests.Session()

    # 1) custom headers
    r = s.get(f"{HTTPBIN}/headers", headers={"User-Agent": "HTTPInspector/1.0", "X-Custom-Header": "TestValue", "Accept-Language": "ru-RU"})
    headers_res = r.json().get("headers", {})
    print("Возвращённые заголовки:", headers_res)
    check(headers_res.get("X-Custom-Header") == "TestValue", "кастомный заголовок работает")

    # 2) query params
    r = s.get(f"{HTTPBIN}/get", params={"search": "python", "limit": "10", "sort": "desc"})
    args = r.json().get("args", {})
    check(args.get("search") == "python" and args.get("limit") == "10" and args.get("sort") == "desc", "параметры запроса отражаются")

    # 3) POST JSON
    json_payload = {"username": "student", "email": "student@example.com", "skills": ["Python", "HTTP", "REST"]}
    r = s.post(f"{HTTPBIN}/post", json=json_payload)
    post_json = r.json().get("json", {})
    check(post_json.get("username") == "student", "POST JSON отражается")

    # 4) POST form
    r = s.post(f"{HTTPBIN}/post", data={"name": "Ivan", "age": "25", "city": "Moscow"})
    form = r.json().get("form", {})
    check(form.get("name") == "Ivan" and form.get("age") == "25" and form.get("city") == "Moscow", "форма POST отражается")

    # 5) status codes
    for code in [200, 404, 500, 301, 401]:
        r = s.get(f"{HTTPBIN}/status/{code}")
        check(r.status_code == code, f"статус {code} обрабатывается")

    # 6) timeout
    try:
        s.get(f"{HTTPBIN}/delay/3", timeout=1)
        check(False, "таймаут обрабатывается")
    except requests.exceptions.RequestException:
        check(True, "таймаут обрабатывается")

    # 7) cookies
    r = s.get(f"{HTTPBIN}/cookies", headers={"Cookie": "session=lab1"})
    cookies = r.json().get("cookies", {})
    check(cookies.get("session") == "lab1", "куки отражаются")

    # 8) basic auth
    r = s.get(f"{HTTPBIN}/basic-auth/student/password", auth=("student", "password"))
    auth_res = r.json()
    check(r.status_code == 200 and auth_res.get("authenticated") and auth_res.get("user") == "student", "basic auth выполнена")


def main() -> int:
    try:
        analyzer_task()
        inspector_task()
    except Exception as e:
        print("Ошибка:", e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
