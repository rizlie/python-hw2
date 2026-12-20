"""Фоновое выполнение задач и сохранение результатов."""

import json
from pathlib import Path

from app.database import SessionLocal
from app.models import Result, Run, TaskType
from app.schemas import PrimeTaskResult, TestTaskResult
from app.tasks import solve_primes, solve_test


def execute_run(run_id: int):
    """Выполняет задачу и сохраняет ее результат."""

    try:
        # Получаем параметры задачи
        with SessionLocal() as db:
            run = db.get(Run, run_id)

            if run is None:
                return

            task = db.get(TaskType, run.task_id)
            task_name = task.name
            parameters = run.parameters

            run.status = "running"
            db.commit()

        # Выполняем вычисления
        if task_name == "test":
            result = solve_test(**parameters)
            result = TestTaskResult.model_validate(result).model_dump()

        elif task_name == "primes":
            result = solve_primes(**parameters)
            result = PrimeTaskResult.model_validate(result).model_dump()

        else:
            raise ValueError("Неизвестный тип задачи")

        # Сохраняем результат в файл
        directory = Path("data/results")
        directory.mkdir(parents=True, exist_ok=True)

        file_path = directory / f"result_{run_id}.json"

        file_path.write_text(
            json.dumps(result, ensure_ascii=False, indent=4),
            encoding="utf-8"
        )

        # Сохраняем результат в базу данных
        with SessionLocal() as db:
            run = db.get(Run, run_id)

            db.add(Result(
                run_id=run_id,
                result_data=result,
                file_path=str(file_path)
            ))

            run.status = "completed"
            db.commit()

    except Exception as error:

        # Сохраняем информацию об ошибке
        with SessionLocal() as db:
            run = db.get(Run, run_id)

            if run is not None:
                run.status = "failed"
                run.error = str(error)
                db.commit()
