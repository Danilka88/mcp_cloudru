"""
Модуль с бизнес-логикой для парсинга резюме.
Содержит функции для загрузки файлов и извлечения текста из различных форматов.
"""
import os
import io
import requests
import fitz  # PyMuPDF
from docx import Document
from striprtf.striprtf import rtf_to_text
from typing import Dict, Any, List, Optional, Tuple

class ResumeParsingError(Exception):
    """Кастомное исключение для ошибок парсинга резюме."""
    pass

def load_and_extract_text(file_url: str) -> str:
    """
    Загружает файл резюме по URL (http/https/file) или с локального пути
    и извлекает из него сырой текст.

    Args:
        file_url: URL файла резюме (может быть http(s)://, file:// или просто путь к файлу).

    Returns:
        Извлеченный сырой текст резюме.

    Raises:
        ResumeParsingError: Если файл не найден, недоступен или не удалось извлечь текст.
    """
    file_content_bytes: Optional[bytes] = None
    file_extension: str = ""

    # 1. Загрузка файла
    try:
        if file_url.startswith("http://") or file_url.startswith("https://"):
            response = requests.get(file_url)
            response.raise_for_status()  # Вызовет исключение для ошибок HTTP
            file_content_bytes = response.content
            file_extension = os.path.splitext(file_url)[1].lower()
        elif file_url.startswith("file://"):
            local_path = file_url[len("file://"):]
            with open(local_path, 'rb') as f:
                file_content_bytes = f.read()
            file_extension = os.path.splitext(local_path)[1].lower()
        else: # Предполагаем локальный путь
            with open(file_url, 'rb') as f:
                file_content_bytes = f.read()
            file_extension = os.path.splitext(file_url)[1].lower()
    except requests.exceptions.RequestException as e:
        raise ResumeParsingError(f"Ошибка загрузки файла по URL '{file_url}': {e}")
    except FileNotFoundError:
        raise ResumeParsingError(f"Файл не найден по пути '{file_url}'.")
    except Exception as e:
        raise ResumeParsingError(f"Неизвестная ошибка при загрузке/чтении файла '{file_url}': {e}")

    if not file_content_bytes:
        raise ResumeParsingError("Содержимое файла пустое.")

    # 2. Извлечение текста в зависимости от формата
    text = ""
    try:
        if file_extension == ".pdf":
            with fitz.open(stream=file_content_bytes, filetype="pdf") as doc:
                for page in doc:
                    text += page.get_text()
        elif file_extension == ".docx":
            doc = Document(io.BytesIO(file_content_bytes))
            for para in doc.paragraphs:
                text += para.text + "\n"
        elif file_extension == ".rtf":
            text = rtf_to_text(file_content_bytes.decode('utf-8', errors='ignore'))
        elif file_extension in [".txt", ".md"]:
            text = file_content_bytes.decode('utf-8', errors='ignore')
        else:
            raise ResumeParsingError(f"Неподдерживаемый формат файла: '{file_extension}'.")
    except ResumeParsingError:
        raise
    except Exception as e:
        raise ResumeParsingError(f"Ошибка извлечения текста из файла '{file_extension}': {e}")

    return text.strip()

# --- Далее будут добавлены функции для структурирования и извлечения ---

def parse_resume_full(file_url: str) -> Dict[str, Any]:
    """
    Основная функция для извлечения текста из файла резюме.
    """
    raw_text = load_and_extract_text(file_url)
    
    return {
        "status": "success",
        "message": "Сырой текст успешно извлечен из файла.",
        "raw_text": raw_text
    }
