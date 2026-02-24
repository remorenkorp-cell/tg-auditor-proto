Локальные инструменты для e2e-проверки RU API.
Самый простой способ: ./tools/run_local.sh up
Остановить: ./tools/run_local.sh down
Перед запуском заполните .env (секреты) вручную.

Stress режим smoke_test:
- запусти python tools/smoke_test.py и выбери режим 2
- сделает 10 прогонов /analyze/channel с паузой 5с

Пример вывода:
run#1 status=200 latency_ms=842 verdict=ok score=72
run#2 status=200 latency_ms=811 verdict=ok score=71
summary successes=10 failures=0 avg_latency_ms=835 max_latency_ms=910
