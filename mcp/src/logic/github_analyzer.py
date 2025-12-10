"""
Модуль с бизнес-логикой для анализа GitHub-репозиториев.
"""
import requests
import re
import json
import os
import tomli # Import tomli
from urllib.parse import urlparse # Import urlparse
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
    Добавлена проверка домена на 'github.com'.
    """
    try:
        parsed_url = urlparse(repo_url)
        if parsed_url.netloc not in ("github.com", "www.github.com"):
            raise ValueError("URL-адрес не ведет на GitHub.")
        
        path = parsed_url.path
        parts = path.strip('/').split('/')
        if len(parts) < 2:
            raise ValueError
        owner = parts[-2]
        repo = parts[-1]
        if not owner or not repo:
            raise ValueError
        return owner, repo
    except (IndexError, ValueError) as e:
        raise ValueError(f"Неверный формат URL-адреса GitHub. Ожидается формат 'https://github.com/owner/repo'. Причина: {e}")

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
    """Парсит 'pyproject.toml' для извлечения зависимостей с использованием tomli."""
    libs = []
    try:
        data = tomli.loads(content)
        # Проверяем стандартные зависимости проекта
        if "project" in data and "dependencies" in data["project"]:
            # Зависимости в pyproject.toml могут быть строками с версиями, поэтому извлекаем только имя
            for dep in data["project"]["dependencies"]:
                match = re.match(r'^[a-zA-Z0-9\-_]+', dep)
                if match:
                    libs.append(match.group(0))
        # Проверяем зависимости Poetry
        if "tool" in data and "poetry" in data["tool"] and "dependencies" in data["tool"]["poetry"]:
            # Игнорируем poetry и python как зависимости
            for dep, _ in data["tool"]["poetry"]["dependencies"].items():
                if dep not in ["python", "poetry"]:
                    libs.append(dep)
    except tomli.TOMLDecodeError:
        # Не удалось распарсить TOML, пропускаем
        pass
    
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

def get_repository_dependencies(owner: str, repo: str, token: Optional[str], default_branch: str) -> Dict[str, Any]:
    """
    Находит и парсит файлы зависимостей в репозитории, используя Git Trees API.
    """
    headers = _get_auth_headers(token)
    found_libs = set()
    found_files = []

    try:
        # 1. Получаем SHA последнего коммита основной ветки
        branch_url = f"https://api.github.com/repos/{owner}/{repo}/branches/{default_branch}"
        branch_info = requests.get(branch_url, headers=headers).json()
        tree_sha = branch_info['commit']['sha']

        # 2. Получаем полное дерево файлов репозитория
        tree_url = f"https://api.github.com/repos/{owner}/{repo}/git/trees/{tree_sha}?recursive=true"
        tree_response = requests.get(tree_url, headers=headers)
        tree_response.raise_for_status()
        tree_data = tree_response.json()

        if not tree_data.get("truncated"):
            # 3. Ищем файлы зависимостей в дереве
            for item in tree_data['tree']:
                filename = os.path.basename(item['path'])
                if filename in DEPENDENCY_FILES:
                    found_files.append(item['path'])
                    
                    # 4. Получаем контент файла по его URL
                    content_response = requests.get(item['url'], headers=headers)
                    content_response.raise_for_status()
                    blob_data = content_response.json()
                    
                    if blob_data.get("encoding") == "base64":
                        import base64
                        content = base64.b64decode(blob_data['content']).decode('utf-8')
                    else:
                        content = blob_data.get('content', '')

                    # 5. Парсим контент
                    new_libs = []
                    if filename == "requirements.txt":
                        new_libs = _parse_requirements_txt(content)
                    elif filename == "pyproject.toml":
                        new_libs = _parse_pyproject_toml(content)
                    elif filename == "package.json":
                        new_libs = _parse_package_json(content)
                    
                    found_libs.update(new_libs)

    except (requests.exceptions.RequestException, KeyError, ValueError) as e:
        # Если что-то пошло не так, возвращаем пустой результат с примечанием
        return {
            "detected_dependencies": [],
            "dependency_files_found": [],
            "analysis_note": f"Ошибка при анализе дерева файлов: {e}"
        }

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
    default_branch = repo_data.get("default_branch", "main")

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
    dependencies_info = get_repository_dependencies(owner, repo, token, default_branch)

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