import pytest
import os
from unittest.mock import patch, MagicMock

import requests # Импортируем requests для мокирования его Response
import base64

from src.logic.github_analyzer import analyze_repository_full, parse_github_url
from src.tools.analyze_github_repo import format_full_analysis # Для форматирования

# Мокированный класс Response для запросов.get
class MockResponse:
    def __init__(self, json_data, status_code=200, content=None, url="mock_url"):
        self._json_data = json_data
        self.status_code = status_code
        self._content = content
        self.url = url
        self.reason = "OK" if status_code == 200 else "Unauthorized" if status_code == 401 else "Error"

    def json(self):
        return self._json_data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError(
                f"{self.status_code} Client Error: {self.reason} for url: {self.url}",
                response=self
            )
    
    @property
    def content(self):
        # Для base64-контента в Git Blob API
        if self._content:
            return self._content.encode('utf-8')
        return b''

def mock_requests_get_side_effect(url, headers=None):
    token_in_headers = headers.get("Authorization", "").replace("token ", "")

    if "https://api.github.com/repos/Danilka88/vtb_app_api" == url:
        return MockResponse({
            "full_name": "Danilka88/vtb_app_api",
            "description": "Описание тестового репозитория.",
            "language": "Python",
            "stargazers_count": 100,
            "forks_count": 50,
            "license": {"spdx_id": "MIT"},
            "default_branch": "main"
        })
    elif "https://api.github.com/repos/Danilka88/vtb_app_api/languages" == url:
        return MockResponse({
            "Python": 90000,
            "JavaScript": 10000
        })
    elif "https://api.github.com/repos/Danilka88/vtb_app_api/branches/main" == url:
        return MockResponse({
            "commit": {"sha": "mock_commit_sha"}
        })
    elif "https://api.github.com/repos/Danilka88/vtb_app_api/git/trees/mock_commit_sha?recursive=true" == url:
        # Для этого запроса токен не всегда обязателен, если репозиторий публичный
        return MockResponse({
            "tree": [
                {"path": "pyproject.toml", "type": "blob", "url": "https://api.github.com/repos/Danilka88/vtb_app_api/git/blobs/pyproject_sha"},
                {"path": "README.md", "type": "blob", "url": "https://api.github.com/repos/Danilka88/vtb_app_api/git/blobs/readme_sha"},
            ],
            "truncated": False
        })
    elif "https://api.github.com/repos/Danilka88/vtb_app_api/git/blobs/pyproject_sha" == url:
        if not token_in_headers: # Если токен отсутствует, имитируем ошибку для получения содержимого
            return MockResponse({"message": "Requires authentication"}, status_code=401)
        # Мокируем содержимое pyproject.toml для tomli
        toml_content = """
        [project]
        name = "my-project"
        dependencies = [
            "fastapi",
            "pydantic>=1.0",
            "sqlalchemy~=1.4",
        ]

        [tool.poetry]
        name = "my-poetry-project"
        dependencies = { python = "^3.9", requests = "^2.28" }
        """
        return MockResponse({
            "content": base64.b64encode(toml_content.encode('utf-8')).decode('utf-8'),
            "encoding": "base64"
        })
    elif url.startswith("https://api.github.com/repos/Danilka88/vtb_app_api") and not token_in_headers:
        # Общий случай для 401, если токен ожидался, но не пришел
        return MockResponse({"message": "Bad credentials"}, status_code=401)
    
    return MockResponse({}, status_code=404, reason="Not Found", url=url)


@pytest.fixture
def mock_analyze_repository_full_responses():
    """Фикстура для мокирования всех запросов requests.get для analyze_repository_full."""
    with patch('requests.get', side_effect=mock_requests_get_side_effect) as mock_get:
        yield mock_get


def test_analyze_github_repository_full_no_token(mock_analyze_repository_full_responses):
    """
    Тестирует анализ репозитория без GITHUB_TOKEN (ограниченный анализ).
    """
    repo_url = "https://github.com/Danilka88/vtb_app_api"
    owner, repo_name = parse_github_url(repo_url)

    # Мокируем os.getenv, чтобы он вернул None для GITHUB_TOKEN
    with patch.dict(os.environ, {"GITHUB_TOKEN": ""}, clear=True):
        full_analysis_data = analyze_repository_full(owner, repo_name, token=os.getenv("GITHUB_TOKEN"))
        
        assert full_analysis_data["repository_info"]["full_name"] == "Danilka88/vtb_app_api"
        assert full_analysis_data["repository_info"]["primary_language"] == "Python" # Базовые данные доступны
        # Ожидаем, что зависимости не будут найдены из-за отсутствия токена
        assert full_analysis_data["tech_stack_analysis"]["detected_dependencies"] == []


def test_analyze_github_repository_full_invalid_url():
    """
    Тестирует обработку невалидного URL.
    """
    # Теперь parse_github_url должен отловить, что домен не github.com
    with pytest.raises(ValueError, match=r"URL-адрес не ведет на GitHub\."):
        parse_github_url("https://notgithub.com/owner/repo")
    
    # А этот должен отловить общий неверный формат
    with pytest.raises(ValueError, match=r"Неверный формат URL-адреса GitHub\. Ожидается формат 'https://github\.com/owner/repo'\."):
        parse_github_url("invalid_url")