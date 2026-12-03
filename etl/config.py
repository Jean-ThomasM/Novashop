from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    db_host: str
    db_name: str
    engineer_user: str
    engineer_password: str

    db_port: int = 5432
    sources_dir: Path = Path("sources")
    reject_dir: Path = Path("rejects")
    logs_dir: Path = Path("logs")

    airflow_ctx_dag_id: str = "manual_cli"
    airflow_ctx_task_id: str = "etl_oltp"

    @property
    def postgres_dsn(self) -> str:
        return (
            f"postgresql://{self.engineer_user}:{self.engineer_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


settings = Settings()  # pyright: ignore[reportCallIssue]
