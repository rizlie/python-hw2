"""API сервиса фонового выполнения задач."""

from concurrent.futures import ProcessPoolExecutor
from contextlib import asynccontextmanager
from multiprocessing import get_context
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.auth import create_token, get_current_user, verify_password
from app.database import SessionLocal, get_db
from app.models import Result, Run, TaskType, User
from app.schemas import (
    LoginRequest,
    PrimeTaskParameters,
    RunRequest,
    TestTaskParameters,
    TokenResponse,
)
from app.seed import seed_database
from app.worker import execute_run


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Инициализирует базу данных и фоновые процессы."""
    seed_database()

    with SessionLocal() as db:
        db.execute(
            update(Run)
            .where(Run.status.in_(["pending", "running"]))
            .values(
                status="failed",
                error="Работа была прервана остановкой сервера"
            )
        )
        db.commit()

    app.state.executor = ProcessPoolExecutor(
        max_workers=4,
        mp_context=get_context("spawn")
    )

    try:
        yield
    finally:
        app.state.executor.shutdown(wait=True)


app = FastAPI(
    title="Сервис фонового выполнения задач",
    lifespan=lifespan
)


@app.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    """Авторизует пользователя и выдает токен."""
    user = db.scalar(
        select(User).where(User.username == data.username)
    )

    if user is None or not verify_password(
        data.password, user.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Неверный логин или пароль"
        )

    return TokenResponse(access_token=create_token(db, user))


@app.get("/tasks")
def list_tasks(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Возвращает доступные типы задач и их схемы."""
    tasks = db.scalars(select(TaskType)).all()

    return [
        {
            "id": task.id,
            "name": task.name,
            "description": task.description,
            "input_schema": task.input_schema,
            "output_schema": task.output_schema
        }
        for task in tasks
    ]


def run_info(run: Run) -> dict:
    """Формирует информацию о запуске."""
    return {
        "id": run.id,
        "task_id": run.task_id,
        "parameters": run.parameters,
        "status": run.status,
        "created_at": run.created_at,
        "error": run.error
    }


def get_owned_run(db: Session, run_id: int, user_id: int) -> Run:
    """Находит запуск, принадлежащий текущему пользователю."""
    run = db.scalar(
        select(Run).where(
            Run.id == run_id,
            Run.user_id == user_id
        )
    )

    if run is None:
        raise HTTPException(status_code=404, detail="Запуск не найден")

    return run


@app.post("/runs", status_code=202)
def start_run(
    data: RunRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Запускает задачу в отдельном процессе."""

    task = db.scalar(
        select(TaskType).where(TaskType.name == data.task_type)
    )

    if task is None:
        raise HTTPException(status_code=404, detail="Тип задачи не найден")

    schemas = {
        "test": TestTaskParameters,
        "primes": PrimeTaskParameters
    }

    try:
        parameters = schemas[task.name].model_validate(
            data.parameters
        ).model_dump()

    except ValidationError as error:
        raise HTTPException(
            status_code=422,
            detail=error.errors(include_context=False)
        )

    run = Run(
        user_id=user.id,
        task_id=task.id,
        parameters=parameters,
        status="pending"
    )

    db.add(run)
    db.commit()
    db.refresh(run)

    run_id = run.id
    response = run_info(run)

    try:
        request.app.state.executor.submit(execute_run, run_id)
    except Exception as error:
        run.status = "failed"
        run.error = str(error)
        db.commit()

        raise HTTPException(
            status_code=503,
            detail="Не удалось запустить вычисления"
        )

    return response


@app.get("/runs")
def list_runs(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Возвращает список запусков текущего пользователя."""
    runs = db.scalars(
        select(Run).where(
            Run.user_id == user.id
        ).order_by(Run.id.desc())
    ).all()

    return [run_info(run) for run in runs]


@app.get("/runs/{run_id}")
def get_run(
    run_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Возвращает статус и параметры конкретного запуска."""
    run = get_owned_run(db, run_id, user.id)

    return run_info(run)


@app.get("/runs/{run_id}/result")
def get_result(
    run_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Возвращает результат задачи или описание ошибки."""
    run = get_owned_run(db, run_id, user.id)

    if run.status == "failed":
        return {"status": run.status, "error": run.error}

    if run.status != "completed":
        return {"status": run.status}

    result = db.scalar(
        select(Result).where(Result.run_id == run_id)
    )

    if result is None:
        raise HTTPException(status_code=404, detail="Результат не найден")

    return {
        "status": run.status,
        "result": result.result_data,
        "file_path": result.file_path,
        "download_url": f"/runs/{run_id}/download"
    }


@app.get("/runs/{run_id}/download")
def download_result(
    run_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Позволяет скачать файл результата собственной задачи."""
    run = get_owned_run(db, run_id, user.id)

    result = db.scalar(
        select(Result).where(Result.run_id == run.id)
    )

    if result is None or not result.file_path:
        raise HTTPException(status_code=404, detail="Файл не найден")

    path = Path(result.file_path)

    if not path.is_file():
        raise HTTPException(status_code=404, detail="Файл не найден")

    return FileResponse(
        path=path,
        filename=path.name,
        media_type="application/json"
    )
