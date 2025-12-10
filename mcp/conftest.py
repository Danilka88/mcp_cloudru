# mcp/conftest.py
import sys
import os

# Добавляем корневую директорию проекта в sys.path
# Это позволяет импортировать модули из 'src' как 'src.module_name'
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

# Это также поможет Pytest обнаружить тесты,
# когда он запускается из родительской директории или с другими путями.
