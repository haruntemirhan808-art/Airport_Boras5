import datetime
import sqlite3
from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, HTTPException, status
from plyer import notification

# If your database file is named "ab5_db" without extension, change this to "ab5_db"
DB_FILE = "ab5_db.db"


def init_db() -> None:
    """Creates the SALARY_DATE table automatically if it does not exist."""
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS SALARY_DATE (
                SDID INTEGER PRIMARY KEY AUTOINCREMENT,
                SDAY INTEGER,
                SMONTH INTEGER,
                SYEAR INTEGER
            )
            """
        )
        conn.commit()


def get_salary_date_from_db() -> datetime.date | None:
    """Fetches the latest salary date record from the SALARY_DATE table."""
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT SDAY, SMONTH, SYEAR FROM SALARY_DATE ORDER BY SDID DESC LIMIT 1"
        )
        row = cursor.fetchone()
        if row and all(row):
            day, month, year = row
            try:
                return datetime.date(year, month, day)
            except ValueError:
                return None
    return None


def save_salary_date_to_db(day: int, month: int, year: int) -> None:
    """Inserts a new salary date record into the SALARY_DATE table."""
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO SALARY_DATE (SDAY, SMONTH, SYEAR) VALUES (?, ?, ?)",
            (day, month, year),
        )
        conn.commit()


def send_salary_notification() -> None:
    """Triggers both a prominent terminal alert and a desktop notification."""
    # ANSI color codes for bold green terminal text
    GREEN = "\033[92m"
    BOLD = "\033[1m"
    RESET = "\033[0m"

    # Terminal notification banner with audio bell (\a)
    terminal_banner = f"""
{GREEN}{BOLD}
================================================================
💰 PAYDAY ALERT! 💰
Your salary day has arrived! Time to check your bank account.
================================================================
{RESET}\a"""

    # Print to terminal log immediately
    print(terminal_banner, flush=True)

    # Fallback attempt for desktop popup
    try:
        notification.notify(
            title="Payday Alert! 💰",
            message="Your salary day has arrived! Time to check your bank account.",
            app_name="FastAPI Salary Tracker",
            timeout=10,
        )
    except Exception as e:
        print(f"[Warning] Desktop notification failed: {e}")


def check_salary_daily() -> None:
    """Background task executed daily at 9:00 AM. Reads directly from the database."""
    target_date = get_salary_date_from_db()
    if target_date is None:
        return

    today = datetime.datetime.now(tz=datetime.timezone.utc).date()
    if today == target_date:
        send_salary_notification()
        print("🎉 Payday! Salary notification sent successfully.")


scheduler = AsyncIOScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. Ensure database table exists before handling requests
    init_db()

    # 2. Start background scheduler
    scheduler.add_job(check_salary_daily, "cron", hour=13, minute=0)
    scheduler.start()

    yield

    scheduler.shutdown()


app = FastAPI(lifespan=lifespan)


@app.post("/set-salary-date")
def set_salary_date(day: int, month: int, year: int) -> dict[str, str]:
    """Validates and saves a new salary date to the database."""
    try:
        valid_date = datetime.date(year, month, day)
        save_salary_date_to_db(day, month, year)
        return {
            "status": "Success",
            "message": f"Salary date configured and stored in database as {valid_date}.",
        }
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid date provided.",
        )


@app.get("/salary-date")
def read_salary_date() -> dict:
    """Retrieves the active salary date from the database and checks status."""
    target_date = get_salary_date_from_db()
    today = datetime.datetime.now(tz=datetime.timezone.utc).date()

    return {
        "today": str(today),
        "target_salary_date": str(target_date) if target_date else "Not set in DB",
        "is_today_payday": today == target_date if target_date else False,
    }