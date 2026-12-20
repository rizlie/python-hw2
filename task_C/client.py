"""Интерактивный клиент для демонстрации работы сервера."""

import json
from getpass import getpass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE_URL = "http://localhost:8000"


def api_request(path, method="GET", data=None, token=None):
    """Отправляет HTTP-запрос к серверу."""
    headers = {"Content-Type": "application/json"}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    body = json.dumps(data).encode() if data is not None else None

    request = Request(
        BASE_URL + path,
        data=body,
        headers=headers,
        method=method
    )

    with urlopen(request, timeout=10) as response:
        return json.loads(response.read())


def show_json(data):
    """Выводит данные в читаемом формате."""
    print(json.dumps(data, ensure_ascii=False, indent=4))


def start_task(token, task_type, seconds):
    """Запускает задачу и возвращает ее идентификатор."""
    result = api_request(
        "/runs",
        method="POST",
        data={
            "task_type": task_type,
            "parameters": {"seconds": seconds}
        },
        token=token
    )

    print(f"Задача запущена. ID: {result['id']}")
    return result["id"]


def download_file(token, run_id):
    """Скачивает файл результата на компьютер."""
    request = Request(
        BASE_URL + f"/runs/{run_id}/download",
        headers={"Authorization": f"Bearer {token}"}
    )

    with urlopen(request, timeout=10) as response:
        content = response.read()

    directory = Path("downloads")
    directory.mkdir(exist_ok=True)

    path = directory / f"result_{run_id}.json"
    path.write_bytes(content)

    print("Файл сохранен:", path.resolve())


def main():
    """Запускает интерактивное меню клиента."""
    print("Сервис фонового выполнения задач")

    username = input("Логин: ")
    password = getpass("Пароль: ")

    try:
        response = api_request(
            "/login",
            method="POST",
            data={
                "username": username,
                "password": password
            }
        )

        token = response["access_token"]

    except (HTTPError, URLError) as error:
        print("Ошибка авторизации:", error)
        return

    print("Авторизация успешна!")

    run_ids = []

    while True:
        print("\n--- МЕНЮ ---")
        print("1. Доступные типы задач")
        print("2. Запустить задачу")
        print("3. Запустить две задачи одновременно")
        print("4. Проверить статусы запомненных задач")
        print("5. Посмотреть результат")
        print("6. Список всех моих запусков")
        print("7. Скачать файл результата")
        print("0. Выход")

        choice = input("Выберите действие: ")

        try:
            if choice == "1":
                show_json(api_request("/tasks", token=token))

            elif choice == "2":
                task_type = input("Тип задачи (test/primes): ")
                seconds = int(input("Количество секунд: "))

                run_id = start_task(token, task_type, seconds)
                run_ids.append(run_id)

            elif choice == "3":
                run_ids.append(start_task(token, "test", 15))
                run_ids.append(start_task(token, "primes", 15))

            elif choice == "4":
                if not run_ids:
                    print("В этой сессии задач еще нет.")

                for run_id in run_ids:
                    result = api_request(
                        f"/runs/{run_id}", token=token
                    )
                    show_json(result)

            elif choice == "5":
                run_id = int(input("ID задачи: "))
                show_json(api_request(
                    f"/runs/{run_id}/result", token=token
                ))

            elif choice == "6":
                show_json(api_request("/runs", token=token))

            elif choice == "7":
                run_id = int(input("ID задачи: "))
                download_file(token, run_id)

            elif choice == "0":
                print("До свидания!")
                break

            else:
                print("Неизвестная команда.")

        except HTTPError as error:
            print("Ошибка сервера:", error.code)
            print(error.read().decode("utf-8"))

        except (URLError, ValueError) as error:
            print("Ошибка:", error)


if __name__ == "__main__":
    main()
