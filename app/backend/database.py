
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR / "projects"
DATABASE_PATH = PROJECT_DIR / "genesis_studio.db"

PROJECT_DIR.mkdir(parents=True, exist_ok=True)


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database():
    with get_connection() as connection:

        # Projects
        connection.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                category TEXT DEFAULT 'Object',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        # Assets
        connection.execute("""
            CREATE TABLE IF NOT EXISTS assets (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                name TEXT NOT NULL,
                file_path TEXT NOT NULL,
                file_format TEXT NOT NULL,
                asset_type TEXT DEFAULT '3D Model',
                created_at TEXT NOT NULL,
                FOREIGN KEY (project_id)
                    REFERENCES projects(id)
                    ON DELETE CASCADE
            )
        """)

        # AI Generation Jobs
        connection.execute("""
            CREATE TABLE IF NOT EXISTS generation_jobs (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                reference_image_path TEXT NOT NULL,
                model_name TEXT NOT NULL DEFAULT 'TripoSR',
                status TEXT NOT NULL DEFAULT 'queued'
                    CHECK (
                        status IN (
                            'queued',
                            'processing',
                            'completed',
                            'failed',
                            'paused'
                        )
                    ),
                parameters_json TEXT DEFAULT '{}',
                result_asset_id TEXT,
                error_message TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,

                FOREIGN KEY (project_id)
                    REFERENCES projects(id)
                    ON DELETE CASCADE,

                FOREIGN KEY (result_asset_id)
                    REFERENCES assets(id)
                    ON DELETE SET NULL
            )
        """)

        # Faster job searches
        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_generation_jobs_status
            ON generation_jobs(status, created_at)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_generation_jobs_project
            ON generation_jobs(project_id, created_at)
        """)


def create_project(project):
    with get_connection() as connection:
        connection.execute("""
            INSERT INTO projects (
                id, name, description, category,
                created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            project["id"],
            project["name"],
            project["description"],
            project["category"],
            project["created_at"],
            project["updated_at"]
        ))


def get_all_projects():
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT * FROM projects
            ORDER BY updated_at DESC
        """).fetchall()

        return [dict(row) for row in rows]


def get_project(project_id):
    with get_connection() as connection:
        row = connection.execute("""
            SELECT * FROM projects WHERE id = ?
        """, (project_id,)).fetchone()

        return dict(row) if row else None


def delete_project(project_id):
    with get_connection() as connection:
        cursor = connection.execute("""
            DELETE FROM projects WHERE id = ?
        """, (project_id,))

        return cursor.rowcount > 0


def create_asset(asset):
    with get_connection() as connection:
        connection.execute("""
            INSERT INTO assets (
                id, project_id, name, file_path,
                file_format, asset_type, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            asset["id"],
            asset["project_id"],
            asset["name"],
            asset["file_path"],
            asset["file_format"],
            asset["asset_type"],
            asset["created_at"]
        ))


def get_project_assets(project_id):
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT * FROM assets
            WHERE project_id = ?
            ORDER BY created_at DESC
        """, (project_id,)).fetchall()

        return [dict(row) for row in rows]


def get_asset(asset_id):
    with get_connection() as connection:
        row = connection.execute("""
            SELECT * FROM assets WHERE id = ?
        """, (asset_id,)).fetchone()

        return dict(row) if row else None


def delete_asset(asset_id):
    with get_connection() as connection:
        row = connection.execute("""
            SELECT * FROM assets WHERE id = ?
        """, (asset_id,)).fetchone()

        if not row:
            return None

        asset = dict(row)

        connection.execute("""
            DELETE FROM assets WHERE id = ?
        """, (asset_id,))

        return asset


# -----------------------------
# AI GENERATION JOB MANAGEMENT
# -----------------------------

def create_generation_job(job):
    with get_connection() as connection:
        connection.execute("""
            INSERT INTO generation_jobs (
                id,
                project_id,
                reference_image_path,
                model_name,
                status,
                parameters_json,
                result_asset_id,
                error_message,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            job["id"],
            job["project_id"],
            job["reference_image_path"],
            job["model_name"],
            job["status"],
            job["parameters_json"],
            job["result_asset_id"],
            job["error_message"],
            job["created_at"],
            job["updated_at"]
        ))


def get_generation_job(job_id):
    with get_connection() as connection:
        row = connection.execute("""
            SELECT * FROM generation_jobs
            WHERE id = ?
        """, (job_id,)).fetchone()

        return dict(row) if row else None


def get_project_generation_jobs(project_id):
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT * FROM generation_jobs
            WHERE project_id = ?
            ORDER BY created_at DESC
        """, (project_id,)).fetchall()

        return [dict(row) for row in rows]


def update_generation_job(
    job_id,
    status,
    updated_at,
    result_asset_id=None,
    error_message=""
):
    with get_connection() as connection:
        cursor = connection.execute("""
            UPDATE generation_jobs
            SET
                status = ?,
                updated_at = ?,
                result_asset_id = ?,
                error_message = ?
            WHERE id = ?
        """, (
            status,
            updated_at,
            result_asset_id,
            error_message,
            job_id
        ))

        return cursor.rowcount > 0
