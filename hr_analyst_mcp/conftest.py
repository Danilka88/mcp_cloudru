# mcp/conftest.py
import sys
import os

# Добавляем родительскую директорию проекта в sys.path
# Это позволяет импортировать 'hr_analyst_mcp' как top-level package
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Это также поможет Pytest обнаружить тесты,
# когда он запускается из родительской директории или с другими путями.