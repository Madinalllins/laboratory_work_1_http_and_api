"""Создание горячего кофе через POST https://api.sampleapis.com/coffee/hot.

Клиент отправляет Content-Type: application/json и Accept: application/json.
JSON-тело запроса — объект с четырьмя обязательными полями:
- title: строка с названием напитка;
- description: строка с описанием;
- ingredients: массив строк с ингредиентами;
- image: строка с URL изображения или пустая строка.

Для лабораторной клиент передаёт эти поля и опускает необязательное поле id,
чтобы сервер присвоил целочисленный идентификатор. Ожидается HTTP 201 с
Location и JSON-объектом напитка, дополненным полем id.

Публичный API: пробные GET из облачной среды вернули HTTP 403 и 502.
Контракт записи описан в документации мока, авторы которой сверяли его
с публичным API. Собственные проверки CRUD выполнены на локальном моке.

Мок: POST без одного из обязательных полей или без JSON Content-Type
вернул 400. Корректное тело без id получило 201, Location и объект с id.
Мок также принял пустое image и строку вместо массива ingredients.
Ограничения длины строк и корректность URL отдельно не проверялись.

Клиент: передаёт тело через requests в JSON, принимает 201 и 200 согласно
тестам и проверяет, что ответ содержит JSON-объект. Типы полей запроса
отдельно не валидирует. Сценарий проверяет, что полученный id — целое число.
"""

import requests

from app.exceptions import CoffeeApiError, CoffeeNotFoundError

JsonObject = dict[str, object]


class SampleApisCoffeeClient:
    def __init__(
        self,
        base_url: str = "https://api.sampleapis.com/coffee/hot",
        timeout: float = 10.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    def list_drinks(self) -> list[JsonObject]:
        data = self._read_json(self._request("GET"))
        if not isinstance(data, list) or not all(
            isinstance(item, dict) for item in data
        ):
            raise CoffeeApiError("Ожидался JSON-массив объектов напитков")
        return data

    def get_drink(self, drink_id: int) -> JsonObject:
        return self._read_drink(self._request("GET", f"/{drink_id}"))

    def create_drink(self, payload: JsonObject) -> JsonObject:
        return self._read_drink(self._request("POST", payload=payload))

    def replace_drink(
        self,
        drink_id: int,
        payload: JsonObject,
    ) -> JsonObject:
        return self._read_drink(self._request("PUT", f"/{drink_id}", payload))

    def update_drink(self, drink_id: int, changes: JsonObject) -> JsonObject:
        response = self._request("PATCH", f"/{drink_id}", changes)
        return self._read_drink(response)

    def delete_drink(self, drink_id: int) -> None:
        self._request("DELETE", f"/{drink_id}")

    def _request(
        self,
        method: str,
        path: str = "",
        payload: JsonObject | None = None,
    ) -> requests.Response:
        url = f"{self._base_url}{path}"
        try:
            response = requests.request(
                method,
                url,
                json=payload,
                headers={"Accept": "application/json"},
                timeout=self._timeout,
                allow_redirects=False,
            )
        except requests.Timeout as error:
            raise CoffeeApiError(
                f"{method} {url}: превышен тайм-аут"
            ) from error
        except requests.RequestException as error:
            raise CoffeeApiError(f"{method} {url}: {error}") from error

        if response.status_code == 404:
            raise CoffeeNotFoundError(f"{method} {url}: HTTP 404")

        expected = (200, 201) if method == "POST" else (200,)
        if method == "DELETE":
            expected = (200, 204)
        if response.status_code not in expected:
            raise CoffeeApiError(
                f"{method} {url}: HTTP {response.status_code}"
            )
        return response

    @staticmethod
    def _read_json(response: requests.Response) -> object:
        content_type = response.headers.get("Content-Type", "")
        media_type = content_type.partition(";")[0].strip().lower()
        if media_type != "application/json":
            raise CoffeeApiError(
                f"{response.url}: ожидался Content-Type application/json"
            )
        if not response.content.strip():
            raise CoffeeApiError(f"{response.url}: пустое JSON-тело")
        try:
            return response.json()
        except requests.exceptions.JSONDecodeError as error:
            raise CoffeeApiError(
                f"{response.url}: некорректный JSON"
            ) from error

    def _read_drink(self, response: requests.Response) -> JsonObject:
        data = self._read_json(response)
        if not isinstance(data, dict):
            raise CoffeeApiError(
                f"{response.url}: ожидался JSON-объект напитка"
            )
        return data
