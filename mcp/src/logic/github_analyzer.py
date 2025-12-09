"""
Модуль с бизнес-логикой для анализа GitHub-репозиториев.
"""
import requests
import re
import json
from typing import Dict, Any, Tuple, List, Optional

# Список файлов зависимостей, которые мы будем искать
DEPENDENCY_FILES = [
    "requirements.txt",
    "pyproject.toml",
    "package.json",
    # "Pipfile", # Можно добавить в будущем
    # "go.mod",
    # "Cargo.toml",
]

def parse_github_url(repo_url: str) -> Tuple[str, str]:
    """
    Извлекает 'owner' и 'repo' из URL-адреса GitHub-репозитория.
    """
    try:
        path = requests.utils.urlparse(repo_url).path
        parts = path.strip('/').split('/')
        if len(parts) < 2:
            raise ValueError
        owner = parts[-2]
        repo = parts[-1]
        if not owner or not repo:
            raise ValueError
        return owner, repo
    except (IndexError, ValueError):
        raise ValueError("Неверный формат URL-адреса GitHub. Ожидается формат 'https://github.com/owner/repo'.")

def _get_auth_headers(token: Optional[str]) -> Dict[str, str]:
    """Формирует заголовки для аутентификации в GitHub API."""
    headers = {
        "Accept": "application/vnd.github.v3+json"
    }
    if token:
        headers["Authorization"] = f"token {token}"
    return headers

def _parse_requirements_txt(content: str) -> List[str]:
    """Парсит 'requirements.txt' файл и извлекает названия пакетов."""
    libs = []
    for line in content.splitlines():
        line = line.strip()
        if line and not line.startswith('#'):
            # Убираем версионирование и другие опции
            match = re.match(r'^[a-zA-Z0-9\-_]+', line)
            if match:
                libs.append(match.group(0))
    return libs

def _parse_pyproject_toml(content: str) -> List[str]:
    """Примитивно парсит 'pyproject.toml' для извлечения зависимостей."""
    # TODO: Использовать полноценный TOML парсер, например tomli
    libs = []
    in_dependencies_section = False
    for line in content.splitlines():
        line = line.strip()
        if line.startswith('[project.dependencies]') or line.startswith('[tool.poetry.dependencies]'):
            in_dependencies_section = True
            continue
        if line.startswith('[') and in_dependencies_section:
            in_dependencies_section = False
            continue
        
        if in_dependencies_section and '=' in line:
            lib = line.split('=')[0].strip().replace('"', '').replace("'", "")
            if lib and not lib.startswith('#'):
                libs.append(lib)
    return libs

def _parse_package_json(content: str) -> List[str]:
    """Парсит 'package.json' и извлекает зависимости."""
    libs = []
    try:
        data = json.loads(content)
        if 'dependencies' in data and isinstance(data['dependencies'], dict):
            libs.extend(data['dependencies'].keys())
        if 'devDependencies' in data and isinstance(data['devDependencies'], dict):
            libs.extend(data['devDependencies'].keys())
    except json.JSONDecodeError:
        # Не удалось распарсить JSON, пропускаем
        pass
    return libs

def get_repository_dependencies(owner: str, repo: str, token: Optional[str]) -> Dict[str, Any]:
    """
    Находит и парсит файлы зависимостей в репозитории.
    """
    headers = _get_auth_headers(token)
    found_libs = set()
    found_files = []

    for filename in DEPENDENCY_FILES:
        search_url = f"https://api.github.com/search/code?q=filename:{filename}+repo:{owner}/{repo}"
        response = requests.get(search_url, headers=headers)
        response.raise_for_status()
        search_results = response.json()

        if search_results.get("items"):
            for item in search_results["items"]:
                found_files.append(item['path'])
                
                # Получаем контент файла
                content_url = item['url']
                content_response = requests.get(content_url, headers={"Accept": "application/vnd.github.v3.raw"})
                content_response.raise_for_status()
                content = content_response.text

                # Парсим в зависимости от типа файла
                new_libs = []
                if filename == "requirements.txt":
                    new_libs = _parse_requirements_txt(content)
                elif filename == "pyproject.toml":
                    new_libs = _parse_pyproject_toml(content)
                elif filename == "package.json":
                    new_libs = _parse_package_json(content)
                
                found_libs.update(new_libs)

    return {
        "detected_dependencies": sorted(list(found_libs)),
        "dependency_files_found": found_files
    }


def analyze_repository_full(owner: str, repo: str, token: Optional[str]) -> Dict[str, Any]:
    """
    Выполняет полный анализ репозитория: базовая информация + зависимости.
    """
    headers = _get_auth_headers(token)

    # 1. Базовая информация
    repo_api_url = f"https://api.github.com/repos/{owner}/{repo}"
    repo_response = requests.get(repo_api_url, headers=headers)
    repo_response.raise_for_status()
    repo_data = repo_response.json()

    # 2. Информация о языках
    languages_api_url = f"{repo_api_url}/languages"
    languages_response = requests.get(languages_api_url, headers=headers)
    languages_response.raise_for_status()
    languages_data = languages_response.json()
    total_bytes = sum(languages_data.values())
    language_distribution = {
        lang: round((bytes_count / total_bytes) * 100, 2)
        for lang, bytes_count in languages_data.items()
    } if total_bytes > 0 else {}

    # 3. Информация о зависимостях
    dependencies_info = get_repository_dependencies(owner, repo, token)

    return {
        "repository_info": {
            "full_name": repo_data.get("full_name"),
            "url": repo_data.get("html_url"),
            "description": repo_data.get("description"),
            "stars": repo_data.get("stargazers_count"),
            "primary_language": repo_data.get("language"),
            "updated_at": repo_data.get("updated_at"),
        },
        "tech_stack_analysis": {
            "language_distribution": language_distribution,
            **dependencies_info # Добавляем информацию о зависимостях
        }
    }
