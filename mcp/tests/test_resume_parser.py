"""
Тест для инструмента parse_resume.

Для запуска:
1. Убедитесь, что файл `resume_demo.pdf` находится в папке `mcp/tests/pdf/`.
2. Запустите из корневой директории `mcp/`: `python tests/test_resume_parser.py`
"""

import asyncio
import os
import json

# Добавляем корневую директорию проекта в sys.path
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.logic.resume_parser import parse_resume_full

async def run_resume_test():
    # Путь к локальному файлу резюме
    file_path = os.path.abspath(os.path.join(
        os.path.dirname(__file__), 'pdf', 'resume_demo.pdf'
    ))
    
    print(f"--- Запуск теста для резюме: {file_path} ---")

    if not os.path.exists(file_path):
        print(f"❌ ОШИБКА: Тестовый файл не найден по пути: {file_path}")
        print("Пожалуйста, поместите ваш `resume_demo.pdf` в папку `mcp/tests/pdf/`.")
        return

    try:
        # Вызываем основную логику парсинга
        # На данном этапе функция возвращает только извлеченный сырой текст
        result_data = parse_resume_full(file_path)

        print("\n--- Результат парсинга ---")
        print(json.dumps(result_data, indent=2, ensure_ascii=False))

        # --- Простые проверки для демонстрации ---
        print("\n--- Проверки ---")
        raw_text = result_data.get("raw_text", "")

        if raw_text and len(raw_text) > 100:
            print("✅ Проверка извлечения текста пройдена (текст не пустой и достаточно длинный).")
            print("\n✅ Тест успешно пройден: извлечение текста завершено успешно!")
        else:
            print("❌ Ошибка: Не удалось извлечь текст из файла или текст слишком короткий.")
            print("\n❌ Тест провален: извлечение текста не удалось.")


    except Exception as e:
        print(f"\n❌ Произошла ошибка во время выполнения теста: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(run_resume_test())
