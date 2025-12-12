"""
Модуль с бизнес-логикой для анализа GitHub-репозиториев.
Асинхронная версия с использованием httpx.
"""
import httpx
import asyncio
import re
import json
import os
import tomli
import base64
from urllib.parse import urlparse
from typing import Dict, Any, Tuple, List, Optional

# Список файлов зависимостей, которые мы будем искать
DEPENDENCY_FILES = [
    "requirements.txt",
    "pyproject.toml",
    "package.json",
]

def parse_github_url(repo_url: str) -> Tuple[str, str]:
    """
    Извлекает 'owner' и 'repo' из URL-адреса GitHub-репозитория.
    """
    try:
        parsed_url = urlparse(repo_url)
        if parsed_url.netloc not in ("github.com", "www.github.com"):
            raise ValueError("URL-адрес не ведет на GitHub.")
        
        path = parsed_url.path.strip('/')
        parts = path.split('/')
        if len(parts) < 2:
            raise ValueError("Неверный формат URL, не найдены 'owner' и 'repo'.")
        owner, repo = parts[0], parts[1]
        if not owner or not repo:
            raise ValueError("Имя 'owner' или 'repo' не может быть пустым.")
        return owner, repo
    except (IndexError, ValueError) as e:
        raise ValueError(f"Неверный формат URL-адреса GitHub: {e}")

def _get_auth_headers(token: Optional[str]) -> Dict[str, str]:
    """Формирует заголовки для аутентификации в GitHub API."""
    headers = {"Accept": "application/vnd.github.v3+json"}
    if token:
        headers["Authorization"] = f"token {token}"
    return headers

def _parse_requirements_txt(content: str) -> List[str]:
    """Парсит 'requirements.txt' файл и извлекает названия пакетов."""
    return [
        match.group(0)
        for line in content.splitlines()
        if line.strip() and not line.startswith('#') and (match := re.match(r'^[a-zA-Z0-9\-_]+', line.strip()))
    ]

def _parse_pyproject_toml(content: str) -> List[str]:
    """Парсит 'pyproject.toml' для извлечения зависимостей с использованием tomli."""
    libs = []
    try:
        data = tomli.loads(content)
        if "project" in data and "dependencies" in data["project"]:
            for dep in data["project"]["dependencies"]:
                if match := re.match(r'^[a-zA-Z0-9\-_]+', dep):
                    libs.append(match.group(0))
        if "tool" in data and "poetry" in data["tool"] and "dependencies" in data["tool"]["poetry"]:
            libs.extend(dep for dep in data["tool"]["poetry"]["dependencies"] if dep != "python")
    except tomli.TOMLDecodeError:
        pass
    return libs

def _parse_package_json(content: str) -> List[str]:
    """Парсит 'package.json' и извлекает зависимости."""
    libs = []
    try:
        data = json.loads(content)
        if isinstance(data.get('dependencies'), dict):
            libs.extend(data['dependencies'].keys())
        if isinstance(data.get('devDependencies'), dict):
            libs.extend(data['devDependencies'].keys())
    except json.JSONDecodeError:
        pass
    return libs

async def get_repository_dependencies(client: httpx.AsyncClient, owner: str, repo: str, default_branch: str) -> Dict[str, Any]:
    """Асинхронно находит и парсит файлы зависимостей в репозитории."""
    found_libs = set()
    found_files = []
    try:
        branch_url = f"https://api.github.com/repos/{owner}/{repo}/branches/{default_branch}"
        branch_response = await client.get(branch_url)
        branch_response.raise_for_status()
        tree_sha = branch_response.json()['commit']['sha']

        tree_url = f"https://api.github.com/repos/{owner}/{repo}/git/trees/{tree_sha}?recursive=true"
        tree_response = await client.get(tree_url)
        tree_response.raise_for_status()
        tree_data = tree_response.json()

        if tree_data.get("truncated"):
            return {
                "analysis_note": "Анализ зависимостей неполный, так как дерево файлов слишком большое."
            }

        dep_files = [item for item in tree_data.get('tree', []) if os.path.basename(item['path']) in DEPENDENCY_FILES]
        
        async def fetch_and_parse(item):
            try:
                content_res = await client.get(item['url'])
                content_res.raise_for_status()
                blob = content_res.json()
                content = base64.b64decode(blob['content']).decode('utf-8')
                filename = os.path.basename(item['path'])
                
                new_libs = []
                if filename == "requirements.txt": new_libs = _parse_requirements_txt(content)
                elif filename == "pyproject.toml": new_libs = _parse_pyproject_toml(content)
                elif filename == "package.json": new_libs = _parse_package_json(content)
                
                return item['path'], new_libs
            except (httpx.RequestError, httpx.HTTPStatusError, KeyError, base64.binascii.Error, UnicodeDecodeError):
                return item['path'], []

        results = await asyncio.gather(*(fetch_and_parse(item) for item in dep_files))
        
        for path, libs in results:
            found_files.append(path)
            found_libs.update(libs)

    except (httpx.RequestError, httpx.HTTPStatusError, KeyError) as e:
        return {"analysis_note": f"Ошибка при анализе зависимостей: {e}"}

    return {
        "detected_dependencies": sorted(list(found_libs)),
        "dependency_files_found": found_files,
    }

async def analyze_repository_full(owner: str, repo: str, token: Optional[str]) -> Dict[str, Any]:
    """Выполняет полный асинхронный анализ репозитория."""
    headers = _get_auth_headers(token)
    async with httpx.AsyncClient(headers=headers, timeout=20.0, follow_redirects=True) as client:
        repo_api_url = f"https://api.github.com/repos/{owner}/{repo}"
        repo_response = await client.get(repo_api_url)
        repo_response.raise_for_status()
        repo_data = repo_response.json()
        default_branch = repo_data.get("default_branch", "main")

        languages_api_url = f"{repo_api_url}/languages"
        
        lang_res, deps_info = await asyncio.gather(
            client.get(languages_api_url),
            get_repository_dependencies(client, owner, repo, default_branch),
            return_exceptions=True
        )

        language_distribution = {}
        if not isinstance(lang_res, Exception):
            try:
                lang_res.raise_for_status()
                languages_data = lang_res.json()
                total_bytes = sum(languages_data.values())
                if total_bytes > 0:
                    language_distribution = {
                        lang: round((bytes_count / total_bytes) * 100, 2)
                        for lang, bytes_count in languages_data.items()
                    }
            except (httpx.HTTPStatusError, KeyError): pass

        if isinstance(deps_info, Exception):
            deps_info = {"analysis_note": f"Внутренняя ошибка: {deps_info}"}

        return {
            "repository_info": {
                "full_name": repo_data.get("full_name"), "url": repo_data.get("html_url"),
                "description": repo_data.get("description"), "stars": repo_data.get("stargazers_count"),
                "primary_language": repo_data.get("language"), "updated_at": repo_data.get("updated_at"),
            },
            "tech_stack_analysis": {
                "language_distribution": language_distribution,
                **deps_info,
            }
        }