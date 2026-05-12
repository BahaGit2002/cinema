from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    jwt_secret: str = "teacinema-dev-secret-change-in-production"
    cors_origins: str = "http://localhost:3000"
    frontend_url: str = "http://localhost:3000"
    api_public_base: str = "http://localhost:4000"
    database_url: str = "postgresql://teacinema:teacinema@localhost:5432/teacinema"
    media_service_grpc_url: str = "localhost:50059"
    media_service_public_url: str = "http://localhost:4200"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
