"""
Простой скрипт для запуска и проверки инструмента analyze_github_repository.

Для использования:
1. Убедитесь, что находитесь в директории `mcp/`.
2. Запустите: `python tests/run_single_test.py`
"""

import sys
import asyncio
import os
import json
from dotenv import load_dotenv

# Добавляем корневую директорию проекта в sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Загружаем переменные окружения (например, GITHUB_TOKEN)
# .env должен находиться в корневой папке mcp
load_dotenv(dotenv_path=os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '.env')))

from src.logic.github_analyzer import analyze_repository_full, parse_github_url
from src.tools.analyze_github_repo import format_full_analysis # Для форматирования

async def run_test():
    repo_url = "https://github.com/Danilka88/vtb_app_api"
    
    print(f"--- Запуск теста для репозитория: {repo_url} ---")
    
    try:
        owner, repo = parse_github_url(repo_url)
        github_token = os.getenv("GITHUB_TOKEN") 

        print(f"Анализируем репозиторий '{owner}/{repo}'...")
        if github_token:
            print("Используется GITHUB_TOKEN для аутентификации.")
        else:
            print("GITHUB_TOKEN не установлен, используются публичные лимиты API.")

        full_analysis_data = analyze_repository_full(owner, repo, token=github_token)

        print("\n--- Отформатированный результат (человекочитаемый) ---")
        print(format_full_analysis(full_analysis_data))

        print("\n--- Структурированные данные (JSON) ---")
        print(json.dumps(full_analysis_data, indent=2, ensure_ascii=False))

        # --- Простые проверки для демонстрации ---
        print("\n--- Проверки ---")
        expected_full_name = "Danilka88/vtb_app_api"
        actual_full_name = full_analysis_data.get("repository_info", {}).get("full_name")

        if actual_full_name == expected_full_name:
            print(f"✅ Проверка имени репозитория пройдена: '{actual_full_name}'")
        else:
            print(f"❌ Ошибка: Имя репозитория не совпадает. Ожидалось '{expected_full_name}', получено '{actual_full_name}'.")
            
        dependencies = full_analysis_data.get("tech_stack_analysis", {}).get("detected_dependencies", [])
        
        if dependencies:
             print(f"✅ Проверка зависимостей пройдена. Найдено {len(dependencies)} зависимостей.")
        else:
             print("⚠️ Внимание: Зависимости не найдены. Проверьте, что в репозитории есть файлы 'requirements.txt' или 'pyproject.toml'.")


    except Exception as e:
        print(f"\n❌ Произошла ошибка во время выполнения теста: {e}")
        import traceback
        traceback.print_exc() # Выводим полный traceback для отладки

if __name__ == "__main__":
    asyncio.run(run_test())
