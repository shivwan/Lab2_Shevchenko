from __future__ import annotations

from copy import deepcopy
from statistics import mean
from typing import Any

from flask import Flask, request
from flask_restx import Api, Namespace, Resource, fields

app = Flask(__name__)
api = Api(
    app,
    version="1.0",
    title="Киносеансы API",
    description="Лабораторная работа №2",
    doc="/",
)

ns = Namespace("screenings", description="Операции с киносеансами")
api.add_namespace(ns)

NUMERIC_FIELDS = {"id", "ticket_price", "duration_minutes", "total_seats", "free_seats", "age_limit"}
ALL_FIELDS = {
    "id",
    "film_title",
    "hall",
    "format",
    "start_time",
    "ticket_price",
    "duration_minutes",
    "total_seats",
    "free_seats",
    "age_limit",
}

screening_model = ns.model(
    "Screening",
    {
        "id": fields.Integer(readonly=True, description="Идентификатор киносеанса"),
        "film_title": fields.String(required=True, description="Название фильма"),
        "hall": fields.String(required=True, description="Зал"),
        "format": fields.String(required=True, description="Формат показа: 2D, 3D, IMAX"),
        "start_time": fields.String(required=True, description="Дата и время начала в формате YYYY-MM-DD HH:MM"),
        "ticket_price": fields.Float(required=True, min=0, description="Цена билета"),
        "duration_minutes": fields.Integer(required=True, min=1, description="Продолжительность фильма в минутах"),
        "total_seats": fields.Integer(required=True, min=1, description="Всего мест"),
        "free_seats": fields.Integer(required=True, min=0, description="Свободных мест"),
        "age_limit": fields.Integer(required=True, min=0, description="Возрастное ограничение"),
    },
)

create_model = ns.model(
    "ScreeningCreate",
    {key: value for key, value in screening_model.items() if key != "id"},
)

update_model = ns.model(
    "ScreeningUpdate",
    {
        "film_title": fields.String(description="Название фильма"),
        "hall": fields.String(description="Зал"),
        "format": fields.String(description="Формат показа"),
        "start_time": fields.String(description="Дата и время начала в формате YYYY-MM-DD HH:MM"),
        "ticket_price": fields.Float(min=0, description="Цена билета"),
        "duration_minutes": fields.Integer(min=1, description="Продолжительность фильма в минутах"),
        "total_seats": fields.Integer(min=1, description="Всего мест"),
        "free_seats": fields.Integer(min=0, description="Свободных мест"),
        "age_limit": fields.Integer(min=0, description="Возрастное ограничение"),
    },
)

SCREENINGS: dict[int, dict[str, Any]] = {
    1: {
        "id": 1,
        "film_title": "Интерстеллар",
        "hall": "Зал 1",
        "format": "IMAX",
        "start_time": "2026-05-10 18:30",
        "ticket_price": 550.0,
        "duration_minutes": 169,
        "total_seats": 120,
        "free_seats": 48,
        "age_limit": 12,
    },
    2: {
        "id": 2,
        "film_title": "Начало",
        "hall": "Зал 2",
        "format": "2D",
        "start_time": "2026-05-10 20:00",
        "ticket_price": 420.0,
        "duration_minutes": 148,
        "total_seats": 80,
        "free_seats": 22,
        "age_limit": 12,
    },
    3: {
        "id": 3,
        "film_title": "Дюна: Часть вторая",
        "hall": "Зал 3",
        "format": "3D",
        "start_time": "2026-05-11 19:15",
        "ticket_price": 620.0,
        "duration_minutes": 166,
        "total_seats": 100,
        "free_seats": 63,
        "age_limit": 16,
    },
}
NEXT_ID = 4


def validate_payload(payload: dict[str, Any], partial: bool = False) -> None:
    required = ALL_FIELDS - {"id"}

    if not partial:
        missing = required - payload.keys()
        if missing:
            ns.abort(400, f"Не заполнены обязательные поля: {', '.join(sorted(missing))}")

    unknown = set(payload.keys()) - required
    if unknown:
        ns.abort(400, f"Неизвестные поля: {', '.join(sorted(unknown))}")

    numeric_limits = {
        "ticket_price": 0,
        "duration_minutes": 1,
        "total_seats": 1,
        "free_seats": 0,
        "age_limit": 0,
    }

    for field_name, minimum in numeric_limits.items():
        if field_name in payload and payload[field_name] < minimum:
            ns.abort(400, f"Поле {field_name} должно быть не меньше {minimum}")

    total_seats = payload.get("total_seats")
    free_seats = payload.get("free_seats")

    if total_seats is not None and free_seats is not None and free_seats > total_seats:
        ns.abort(400, "Свободных мест не может быть больше общего количества мест")


def get_next_id() -> int:
    global NEXT_ID

    value = NEXT_ID
    NEXT_ID += 1
    return value


@ns.route("")
class ScreeningList(Resource):
    @ns.param("sort_by", "Поле для сортировки", enum=sorted(ALL_FIELDS))
    @ns.param("order", "Порядок сортировки", enum=["asc", "desc"])
    @ns.marshal_list_with(screening_model)
    def get(self):
        """Возвращает список киносеансов с сортировкой по любому полю."""
        sort_by = request.args.get("sort_by", "id")
        order = request.args.get("order", "asc")

        if sort_by not in ALL_FIELDS:
            ns.abort(400, f"Сортировка по полю {sort_by} не поддерживается")

        if order not in {"asc", "desc"}:
            ns.abort(400, "Параметр order должен быть asc или desc")

        records = list(deepcopy(SCREENINGS).values())
        return sorted(records, key=lambda item: item[sort_by], reverse=(order == "desc"))

    @ns.expect(create_model, validate=True)
    @ns.marshal_with(screening_model, code=201)
    def post(self):
        """Добавляет новый киносеанс."""
        payload = api.payload or {}
        validate_payload(payload)

        record_id = get_next_id()
        record = {"id": record_id, **payload}
        SCREENINGS[record_id] = record

        return record, 201


@ns.route("/stats")
class ScreeningStats(Resource):
    @ns.param("field", "Числовое поле для расчета статистики", enum=sorted(NUMERIC_FIELDS - {"id"}))
    def get(self):
        """Возвращает среднее, минимальное и максимальное значение по числовым полям."""
        field = request.args.get("field")
        fields_for_stats = [field] if field else sorted(NUMERIC_FIELDS - {"id"})

        if field and field not in NUMERIC_FIELDS - {"id"}:
            ns.abort(400, f"Статистика по полю {field} не поддерживается")

        records = list(SCREENINGS.values())

        if not records:
            return {name: {"min": None, "max": None, "mean": None} for name in fields_for_stats}

        result = {}

        for field_name in fields_for_stats:
            values = [record[field_name] for record in records]
            result[field_name] = {
                "min": min(values),
                "max": max(values),
                "mean": round(mean(values), 2),
            }

        return result


@ns.route("/<int:screening_id>")
@ns.param("screening_id", "Идентификатор киносеанса")
class ScreeningItem(Resource):
    @ns.marshal_with(screening_model)
    def get(self, screening_id: int):
        """Возвращает киносеанс по идентификатору."""
        if screening_id not in SCREENINGS:
            ns.abort(404, "Киносеанс не найден")

        return deepcopy(SCREENINGS[screening_id])

    @ns.expect(create_model, validate=True)
    @ns.marshal_with(screening_model)
    def put(self, screening_id: int):
        """Полностью обновляет киносеанс по идентификатору."""
        if screening_id not in SCREENINGS:
            ns.abort(404, "Киносеанс не найден")

        payload = api.payload or {}
        validate_payload(payload, partial=False)

        updated = {"id": screening_id, **payload}

        if updated["free_seats"] > updated["total_seats"]:
            ns.abort(400, "Свободных мест не может быть больше общего количества мест")

        SCREENINGS[screening_id] = updated
        return deepcopy(updated)

    @ns.expect(update_model, validate=True)
    @ns.marshal_with(screening_model)
    def patch(self, screening_id: int):
        """Частично обновляет киносеанс по идентификатору."""
        if screening_id not in SCREENINGS:
            ns.abort(404, "Киносеанс не найден")

        payload = api.payload or {}
        validate_payload(payload, partial=True)

        if not payload:
            ns.abort(400, "Не переданы поля для обновления")

        updated = {**SCREENINGS[screening_id], **payload}

        if updated["free_seats"] > updated["total_seats"]:
            ns.abort(400, "Свободных мест не может быть больше общего количества мест")

        SCREENINGS[screening_id] = updated
        return deepcopy(updated)

    @ns.response(204, "Киносеанс удален")
    def delete(self, screening_id: int):
        """Удаляет киносеанс по идентификатору."""
        if screening_id not in SCREENINGS:
            ns.abort(404, "Киносеанс не найден")

        del SCREENINGS[screening_id]
        return "", 204


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=True)