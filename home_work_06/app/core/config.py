from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Настройки приложения. Переменные окружения имеют приоритет над файлом .env."""

    # Пустое MODEL_API_KEY= в образце оставляет значение None.
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True)
    app_name: str = "Черновики поддержки"
    # SecretStr скрывает ключ при печати настроек. Сам файл .env остаётся открытым текстом.
    model_api_key: SecretStr | None = None
