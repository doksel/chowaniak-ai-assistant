import os

# Settings требует LLM_MODEL; в тестах модель не вызывается.
os.environ.setdefault("LLM_MODEL", "test-model")
