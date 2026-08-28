# Bomonti – Управленческий учёт для швейного производства

**Bomonti** — это MVP системы управленческого учёта, разработанной специально для небольших швейных производств.

## Технологии
- Python 3.10+
- Streamlit
- SQLAlchemy + Alembic
- SQLite (можно заменить на PostgreSQL)
- Pandas, Plotly

## Установка и запуск

Клонируйте репозиторий:
   ```bash
   git clone https://github.com/ваш_логин/bomonti-mvp.git
   cd bomonti-mvp

1. Создайте виртуальное окружение и активируйте:

bash
python -m venv venv
venv\Scripts\activate   # Windows
# source venv/bin/activate   # Linux/macOS

2. Установите зависимости:

bash
pip install -r requirements.txt

3. Если requirements.txt нет, установите вручную:

bash
pip install streamlit pandas plotly sqlalchemy alembic openpyxl

4. Создайте базу данных:

bash
alembic upgrade head

5. Или напрямую:

bash
python -c "from models import Base; from db import engine; Base.metadata.create_all(engine)"

6. Запустите приложение:

bash
streamlit run app.py