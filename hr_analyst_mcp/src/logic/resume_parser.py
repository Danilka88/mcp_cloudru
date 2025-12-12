"""
Модуль с бизнес-логикой для парсинга резюме.
Содержит функции для загрузки файлов и извлечения текста из различных форматов.
"""
import os
import io
import json
import httpx 
import fitz  # PyMuPDF
from docx import Document
from striprtf.striprtf import rtf_to_text
from typing import Dict, Any, List, Optional, Tuple

from anyio import to_thread 
from fastmcp import Context
from opentelemetry import trace
from mcp.shared.exceptions import McpError, ErrorData

# OpenTelemetry tracer
tracer = trace.get_tracer(__name__)

class ResumeParsingError(Exception):
    """Кастомное исключение для ошибок парсинга резюме."""
    pass

async def _blocking_file_read(file_path: str) -> bytes:
    """Вспомогательная функция для блокирующего чтения файла."""
    with open(file_path, 'rb') as f:
        return f.read()

async def _blocking_pdf_parse(file_content_bytes: bytes) -> str:
    """Вспомогательная функция для блокирующего парсинга PDF."""
    text = ""
    with fitz.open(stream=file_content_bytes, filetype="pdf") as doc:
        for page in doc:
            text += page.get_text()
    return text

async def _blocking_docx_parse(file_content_bytes: bytes) -> str:
    """Вспомогательная функция для блокирующего парсинга DOCX."""
    text = ""
    doc = Document(io.BytesIO(file_content_bytes))
    for para in doc.paragraphs:
        text += para.text + "\n"
    return text

async def _blocking_rtf_parse(file_content_bytes: bytes) -> str:
    """Вспомогательная функция для блокирующего парсинга RTF."""
    return rtf_to_text(file_content_bytes.decode('utf-8', errors='ignore'))

async def load_and_extract_text(file_url: str, ctx: Optional[Context] = None) -> str:
    """
    Загружает файл резюме по URL (http/https/file) или с локального пути
    и извлекает из него сырой текст.

    Args:
        file_url (str): URL файла резюме (может быть http(s)://, file:// или просто путь к файлу).
        ctx (Optional[Context]): Контекст вызова для логирования и отслеживания прогресса.

    Returns:
        str: Извлеченный сырой текст резюме.

    Raises:
        McpError: Если файл не найден, недоступен или не удалось извлечь текст.
    """
    with tracer.start_as_current_span("load_and_extract_text") as span:
        span.set_attribute("file_url", file_url)
        if ctx:
            await ctx.info(f"🚀 Начинаем загрузку и извлечение текста из: {file_url}")
            await ctx.report_progress(progress=0, total=100)

        file_content_bytes: Optional[bytes] = None
        file_extension: str = ""

        try:
            if file_url.startswith("http://") or file_url.startswith("https://"):
                if ctx:
                    await ctx.info("📡 Загрузка файла по HTTP/HTTPS.")
                    await ctx.report_progress(progress=10, total=100)
                async with httpx.AsyncClient(timeout=60.0) as client: 
                    response = await client.get(file_url)
                    response.raise_for_status()
                    file_content_bytes = response.content
                file_extension = os.path.splitext(file_url)[1].lower()
            elif file_url.startswith("file://"):
                local_path = file_url[len("file://"):]
                if ctx:
                    await ctx.info(f"📁 Загрузка файла с локального пути: {local_path}")
                    await ctx.report_progress(progress=10, total=100)
                file_content_bytes = await to_thread(_blocking_file_read, local_path) 
                file_extension = os.path.splitext(local_path)[1].lower()
            else: 
                if ctx:
                    await ctx.info(f"📁 Загрузка файла с локального пути: {file_url}")
                    await ctx.report_progress(progress=10, total=100)
                file_content_bytes = await to_thread(_blocking_file_read, file_url) 
                file_extension = os.path.splitext(file_url)[1].lower()
        except httpx.RequestError as e: 
            error_message = f"❌ Ошибка загрузки файла по URL '{file_url}': {e}"
            if ctx: await ctx.error(error_message)
            span.set_attribute("success", False)
            span.set_attribute("error.message", str(e))
            raise McpError(ErrorData(code=-32603, message=error_message))
        except FileNotFoundError:
            error_message = f"❌ Файл не найден по пути '{file_url}'."
            if ctx: await ctx.error(error_message)
            span.set_attribute("success", False)
            span.set_attribute("error.message", error_message)
            raise McpError(ErrorData(code=-32602, message=error_message))
        except Exception as e:
            error_message = f"❌ Неизвестная ошибка при загрузке/чтении файла '{file_url}': {e}"
            if ctx: await ctx.error(error_message)
            span.set_attribute("success", False)
            span.set_attribute("error.message", str(e))
            raise McpError(ErrorData(code=-32603, message=error_message))

        if not file_content_bytes:
            error_message = "❌ Содержимое файла пустое."
            if ctx: await ctx.error(error_message)
            span.set_attribute("success", False)
            span.set_attribute("error.message", error_message)
            raise McpError(ErrorData(code=-32603, message=error_message))

        if ctx:
            await ctx.info(f"📄 Извлечение текста из файла ({file_extension}).")
            await ctx.report_progress(progress=50, total=100)
        
        text = ""
        try:
            if file_extension == ".pdf":
                text = await to_thread(_blocking_pdf_parse, file_content_bytes) 
            elif file_extension == ".docx":
                text = await to_thread(_blocking_docx_parse, file_content_bytes) 
            elif file_extension == ".rtf":
                text = await to_thread(_blocking_rtf_parse, file_content_bytes) 
            elif file_extension in [".txt", ".md"]:
                text = file_content_bytes.decode('utf-8', errors='ignore')
            else:
                error_message = f"❌ Неподдерживаемый формат файла: '{file_extension}'."
                if ctx: await ctx.error(error_message)
                span.set_attribute("success", False)
                span.set_attribute("error.message", error_message)
                raise McpError(ErrorData(code=-32602, message=error_message))
        except McpError:
            raise 
        except Exception as e:
            error_message = f"❌ Ошибка извлечения текста из файла '{file_extension}': {e}"
            if ctx: await ctx.error(error_message)
            span.set_attribute("success", False)
            span.set_attribute("error.message", str(e))
            raise McpError(ErrorData(code=-32603, message=error_message))
        
        if ctx:
            await ctx.info("✅ Извлечение текста завершено успешно.")
            await ctx.report_progress(progress=100, total=100)
        span.set_attribute("success", True)
        return text.strip()

async def parse_resume_full(file_url: str, ctx: Optional[Context] = None) -> Dict[str, Any]:
    """
    Основная асинхронная функция для извлечения текста из файла резюме
    и его дальнейшей предварительной обработки.

    Args:
        file_url (str): URL файла резюме (может быть http(s)://, file:// или просто путь к файлу).
        ctx (Optional[Context]): Контекст вызова для логирования и отслеживания прогресса.

    Returns:
        Dict[str, Any]: Словарь с извлеченным сырым текстом и статусом.

    Raises:
        McpError: Если произошла ошибка при парсинге резюме.
    """
    with tracer.start_as_current_span("parse_resume_full") as span:
        span.set_attribute("file_url", file_url)
        if ctx:
            await ctx.info(f"🚀 Начинаем полный парсинг резюме: {file_url}")
            await ctx.report_progress(progress=0, total=100)
        
        try:
            raw_text = await load_and_extract_text(file_url, ctx)
            
            if ctx:
                await ctx.info("✅ Сырой текст успешно извлечен из файла.")
                await ctx.report_progress(progress=100, total=100)
            span.set_attribute("success", True)
            
            return {
                "status": "success",
                "message": "Сырой текст успешно извлечен из файла.",
                "raw_text": raw_text
            }
        except McpError as e:
            if ctx:
                await ctx.error(f"❌ Ошибка при парсинге резюме: {e.args[0].message}")
            span.set_attribute("success", False)
            span.set_attribute("error.message", e.args[0].message)
            raise e
        except Exception as e:
            error_message = f"❌ Неизвестная ошибка при парсинге резюме: {e}"
            if ctx:
                await ctx.error(error_message)
            span.set_attribute("success", False)
            span.set_attribute("error.message", str(e))
            raise McpError(ErrorData(code=-32603, message=error_message))