"""
Задание 1 — микросервисная платформа обучения.

Запуск (5 терминалов, EVENT_BUS=memory по умолчанию):
  python course_service.py
  python progress_service.py
  python recommendation_service.py
  set INSTANCE_ID=rec-2 && python recommendation_service.py  # порт 8104 — см. ниже
  python gateway.py

Второй recommendation: в recommendation_service.py сменить PORT=8104 или:
  set INSTANCE_ID=rec-2
  set PORT=8104  (нужно добавить в env — проще запустить с правкой порта)

Чеклист проверки — python manual_check.py
"""

B = "http://127.0.0.1:8100"

STEPS = """
================================================================================
ЗАДАНИЕ 1 — Online Learning Platform
Gateway: {b}
================================================================================

0. Получить JWT
   POST {b}/api/auth/token
   Body: {{"student_id": "student1"}}
   → token в ответе

1. Список курсов
   GET {b}/api/courses
   Header: Authorization: Bearer <token>
   → 200, список курсов

2. Просмотр урока (gRPC Progress + Kafka event)
   POST {b}/api/progress/watch
   Body: {{"course_id":"c1","lesson_id":"c1-l1","watch_seconds":120}}
   → completion_percent, lessons_watched

3. Прогресс курса
   GET {b}/api/progress/c1
   → % завершения

4. Рекомендации (после watch подождать 1 сек)
   GET {b}/api/recommendations
   → items с рекомендациями

5. Dashboard
   GET {b}/dashboard/student/student1
   → current_course, completion_percent, recommendations, dropout_risk

6. Rate limit (опционально)
   51 запрос GET /api/courses подряд → 429

Сервисы:
  Course        :8101   GET /health
  Progress gRPC :50051
  Recommendation:8103
  Gateway       :8100
"""


def main() -> None:
    print(__doc__ or "")
    print(STEPS.format(b=B))


if __name__ == "__main__":
    main()
