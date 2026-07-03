from setuptools import find_packages, setup


runtime_dependencies = [
    "beautifulsoup4>=4.12.0",
    "fastapi>=0.115.0",
    "httpx>=0.27.0",
    "lxml>=5.0.0",
    "pydantic>=2.8.0",
    "sentence-transformers>=3.0.0",
    "uvicorn>=0.30.0",
]


setup(
    name="mutual-funds-rag-chatbot",
    version="0.2.0",
    description="API-first Python backend for a source-grounded mutual funds RAG chatbot.",
    packages=find_packages(include=["backend", "backend.*"]),
    python_requires=">=3.9",
    install_requires=runtime_dependencies,
    extras_require={"test": ["pytest>=8.0.0"]},
)

