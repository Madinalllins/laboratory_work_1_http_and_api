from argparse import ArgumentParser
from uuid import uuid4

import requests

from app.client import JsonObject, SampleApisCoffeeClient
from app.exceptions import CoffeeApiError, CoffeeNotFoundError


def _check_fields(
    actual: JsonObject, expected: JsonObject, step: str
) -> None:
    for field, value in expected.items():
        if field not in actual or actual[field] != value:
            raise ValueError(
                f"{step}: поле {field!r}, ожидалось {value!r}, "
                f"получено {actual.get(field)!r}"
            )


def main(client: SampleApisCoffeeClient | None = None) -> int:
    if client is None:
        client = SampleApisCoffeeClient()
    marker = uuid4().hex[:8]
    created_id = None
    try:
        drinks = client.list_drinks()
        print(f"GET: в каталоге {len(drinks)} напитков")

        payload = {
            "title": f"Кофе группы {marker}",
            "description": "Чёрный кофе",
            "ingredients": ["Кофе", "Вода"],
            "image": "",
        }
        try:
            created = client.create_drink(payload)
        except CoffeeApiError as error:
            if isinstance(error.__cause__, requests.Timeout):
                print(
                    "Результат POST неизвестен. "
                    "Проверьте каталог вручную по метке группы."
                )
            raise

        drink_id = created.get("id")
        if type(drink_id) is not int:
            raise ValueError("POST: в ответе нет целочисленного id")
        created_id = drink_id
        print(f"POST: создан напиток id={created_id}, метка {marker}")

        saved = client.get_drink(created_id)
        _check_fields(saved, {**payload, "id": created_id}, "GET после POST")
        print("GET: сохранённые поля совпали с отправленными")

        replacement = {
            "title": f"Капучино группы {marker}",
            "description": "Эспрессо с молочной пеной",
            "ingredients": ["Эспрессо", "Молоко"],
            "image": "https://example.com/cappuccino.jpg",
        }
        client.replace_drink(created_id, replacement)
        replaced = client.get_drink(created_id)
        _check_fields(
            replaced, {**replacement, "id": created_id}, "GET после PUT"
        )
        print("PUT → GET: все переданные поля заменены")

        changes = {"description": "Капучино с плотной молочной пеной"}
        client.update_drink(created_id, changes)
        updated = client.get_drink(created_id)
        _check_fields(updated, {**replaced, **changes}, "GET после PATCH")
        print("PATCH → GET: описание изменилось, остальные поля сохранились")

        client.delete_drink(created_id)
        try:
            client.get_drink(created_id)
        except CoffeeNotFoundError:
            print(f"DELETE → GET: id={created_id} удалён (HTTP 404)")
            created_id = None
        else:
            raise ValueError(f"После DELETE напиток id={created_id} доступен")
    except (CoffeeApiError, ValueError) as error:
        print(f"Ошибка: {error}. Метка группы: {marker}")
        return 1
    finally:
        if created_id is not None:
            try:
                client.delete_drink(created_id)
                print(f"Очистка: напиток id={created_id} удалён")
            except CoffeeNotFoundError:
                pass
            except CoffeeApiError as error:
                print(f"Не удалось удалить id={created_id}: {error}")
    return 0


if __name__ == "__main__":
    parser = ArgumentParser(
        description="Сценарий работы с каталогом горячих напитков"
    )
    parser.add_argument(
        "--base-url",
        help="URL коллекции, например http://127.0.0.1:8000/coffee/hot",
    )
    args = parser.parse_args()
    client = None
    if args.base_url is not None:
        client = SampleApisCoffeeClient(base_url=args.base_url)
    raise SystemExit(main(client))
