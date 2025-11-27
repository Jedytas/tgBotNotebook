from sqlalchemy.orm import Session
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from db.models import Base, Task
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL не найден в переменных окружения! Укажите строку подключения к PostgreSQL.")

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)


def get_db():
    """Получить сессию БД"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_user_tasks(db: Session, user_id: int):
    """Получить все задачи пользователя"""
    return db.query(Task).filter(Task.user_id == user_id).order_by(Task.created_at.desc()).all()


def add_task(db: Session, user_id: int, text: str):
    """Добавить новую задачу"""
    task = Task(user_id=user_id, text=text)
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def get_task_by_id(db: Session, task_id: int, user_id: int):
    """Получить задачу по ID"""
    return db.query(Task).filter(Task.id == task_id, Task.user_id == user_id).first()


def update_task(db: Session, task_id: int, user_id: int, new_text: str):
    """Обновить текст задачи"""
    task = db.query(Task).filter(Task.id == task_id, Task.user_id == user_id).first()
    if task:
        task.text = new_text
        db.commit()
        db.refresh(task)
        return True
    return False


def delete_task(db: Session, task_id: int, user_id: int):
    """Удалить задачу (выполнить)"""
    task = db.query(Task).filter(Task.id == task_id, Task.user_id == user_id).first()
    if task:
        db.delete(task)
        db.commit()
        return True
    return False

