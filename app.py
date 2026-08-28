import streamlit as st
import pandas as pd
from db import get_db
from models import (
    Product, ProductVariant, Order, Counterparty, Account,
    Fund, Employee, Operation, ProductionOperation, Liability
)
from datetime import datetime, timedelta
import plotly.express as px

st.set_page_config(
    page_title="Bomonti – Управленческий учёт",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("Управленческий учёт швейного производства Bomonti")

st.sidebar.title("Навигация")
page = st.sidebar.radio(
    "Разделы",
    [
        "Продукты", "Заказы", "Контрагенты", "Счета",
        "Сотрудники", "Фонды", "Операции", "Производство",
        "Отчёты", "Дашборд"
    ]
)

# ------------------ ОБЩИЕ КОНСТАНТЫ И ФУНКЦИИ ------------------
CATEGORY_OPTIONS = ["Верхняя одежда", "Лёгкая одежда", "Бельё", "Аксессуары"]
SIZE_OPTIONS = ["XXS", "XS", "S", "M", "L", "XL", "XXL"]
CATEGORY_PREFIX = {
    "Верхняя одежда": "В",
    "Лёгкая одежда": "Л",
    "Бельё": "Б",
    "Аксессуары": "А"
}
TISSUE_OPTIONS = [
    "Не указан", "Пенье", "Кулир", "Футер", "Интерлок", "Рибана", "Велюр",
    "Флис", "Сатин", "Поплин", "Вискоза", "Полиэстер", "Хлопок", "Лён",
    "Деним", "Шерсть", "Кашемир", "Твид", "Шифон", "Креп", "Жаккард",
    "Трикотаж", "Микрофибра", "Другое"
]
STATUS_OPTIONS = ["в работе", "завершён", "отменён"]

def generate_sku(category: str, db_session) -> str:
    prefix = CATEGORY_PREFIX.get(category, "X")
    year = datetime.now().strftime("%y")
    count = db_session.query(Product).filter(
        Product.sku.startswith(f"{prefix}-{year}-")
    ).count()
    return f"{prefix}-{year}-{count+1:03d}"

def get_or_create_client(client_name: str, db_session) -> int:
    if not client_name.strip():
        return None
    client = db_session.query(Counterparty).filter(
        Counterparty.name == client_name,
        Counterparty.type == "клиент"
    ).first()
    if not client:
        client = Counterparty(name=client_name, type="клиент", inn="", contact="")
        db_session.add(client)
        db_session.commit()
        db_session.refresh(client)
    return client.id

def get_account_balance(account_id: int, db_session) -> float:
    ops = db_session.query(Operation).filter(Operation.account_id == account_id).all()
    balance = 0.0
    for op in ops:
        if op.type == "приход":
            balance += op.amount
        elif op.type == "расход":
            balance -= op.amount
        # переводы обрабатываются отдельно, упрощённо
    return balance

# ------------------ ИНИЦИАЛИЗАЦИЯ СОСТОЯНИЙ ДЛЯ ПРОДУКТОВ ------------------
def init_add_state():
    defaults = {
        "add_name": "",
        "add_category": CATEGORY_OPTIONS[0],
        "add_fabric_type": "Не указан",
        "add_fabric_custom": "",
        "add_density": None,
        "add_fabric_width": None,
        "add_fabric_consumption": None,
        "add_price": None,
        "add_cost": None,
        "add_is_active": True,
        "add_description": "",
        "add_temp_sizes": [],
        "reset_add_form": False
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val

def reset_add_state():
    st.session_state.add_name = ""
    st.session_state.add_category = CATEGORY_OPTIONS[0]
    st.session_state.add_fabric_type = "Не указан"
    st.session_state.add_fabric_custom = ""
    st.session_state.add_density = None
    st.session_state.add_fabric_width = None
    st.session_state.add_fabric_consumption = None
    st.session_state.add_price = None
    st.session_state.add_cost = None
    st.session_state.add_is_active = True
    st.session_state.add_description = ""
    st.session_state.add_temp_sizes = []
    st.session_state.reset_add_form = False

# =============================================================================
# РАЗДЕЛ: ПРОДУКТЫ
# =============================================================================
if page == "Продукты":
    st.header("Справочник изделий (продуктов)")
    db = next(get_db())
    init_add_state()
    if st.session_state.reset_add_form:
        reset_add_state()
        st.rerun()

    products = db.query(Product).all()
    if products:
        data = []
        for p in products:
            sizes_str = ", ".join([f"{v.size}:{v.quantity}" for v in p.variants]) if p.variants else ""
            data.append({
                "Артикул": p.sku, "Название": p.name, "Категория": p.category,
                "Тип ткани": p.fabric_type or "", "Плотность": p.density or "",
                "Ширина": p.fabric_width or "", "Расход": p.fabric_consumption or "",
                "Размеры (кол-во)": sizes_str, "Цена": p.price or "", "Себест.": p.cost or "",
                "Активен": "Да" if p.is_active else "Нет"
            })
        st.dataframe(pd.DataFrame(data), width='stretch', hide_index=True)
    else:
        st.info("Список изделий пуст. Добавьте первое изделие.")

    with st.expander("Добавить новое изделие", expanded=True):
        st.subheader("Размеры и количество")
        col_size, col_qty, col_btn = st.columns([1.5, 1, 0.7])
        with col_size:
            selected_size = st.selectbox("Выберите размер", options=SIZE_OPTIONS, key="add_size_select")
        with col_qty:
            qty = st.number_input("Количество", min_value=0, step=1, value=0, key="add_qty_input")
        with col_btn:
            if st.button("➕ Добавить размер", key="add_size_btn"):
                if selected_size and qty > 0:
                    existing = next((item for item in st.session_state.add_temp_sizes if item["size"] == selected_size), None)
                    if existing:
                        existing["quantity"] += qty
                    else:
                        st.session_state.add_temp_sizes.append({"size": selected_size, "quantity": qty})
                    st.rerun()
                else:
                    st.error("Выберите размер и укажите количество > 0")

        if st.session_state.add_temp_sizes:
            st.write("Добавленные размеры:")
            for idx, item in enumerate(st.session_state.add_temp_sizes):
                col1, col2, col3 = st.columns([1, 1, 0.3])
                with col1:
                    st.write(f"**{item['size']}**")
                with col2:
                    st.write(f"{item['quantity']} шт.")
                with col3:
                    if st.button("🗑️", key=f"remove_add_{idx}"):
                        st.session_state.add_temp_sizes.pop(idx)
                        st.rerun()
        else:
            st.info("Пока не добавлено ни одного размера.")

        st.divider()
        with st.form("add_product_form"):
            st.text_input("Название*", key="add_name")
            st.selectbox("Категория*", CATEGORY_OPTIONS, key="add_category")
            fabric_type_selected = st.selectbox("Тип ткани", options=TISSUE_OPTIONS, key="add_fabric_type")
            if fabric_type_selected == "Другое":
                st.text_input("Укажите свой тип ткани", key="add_fabric_custom")
            st.number_input("Плотность ткани (г/м²)", value=st.session_state.add_density, step=1.0, format="%.1f", key="add_density")
            st.number_input("Ширина ткани (см)", value=st.session_state.add_fabric_width, step=1.0, format="%.1f", key="add_fabric_width")
            st.number_input("Норма расхода ткани (м/шт)", value=st.session_state.add_fabric_consumption, step=0.01, format="%.2f", key="add_fabric_consumption")
            st.number_input("Розничная цена (руб)", value=st.session_state.add_price, step=1.0, format="%.2f", key="add_price")
            st.number_input("Плановая себестоимость (руб)", value=st.session_state.add_cost, step=1.0, format="%.2f", key="add_cost")
            st.checkbox("Активно", key="add_is_active")
            st.text_area("Описание", key="add_description")

            if st.form_submit_button("Сохранить"):
                if not st.session_state.add_name or not st.session_state.add_category:
                    st.error("Название и категория обязательны.")
                else:
                    fabric_type = (st.session_state.add_fabric_custom if st.session_state.add_fabric_type == "Другое" else None) if st.session_state.add_fabric_type == "Другое" else (None if st.session_state.add_fabric_type == "Не указан" else st.session_state.add_fabric_type)
                    density_val = st.session_state.add_density if st.session_state.add_density and st.session_state.add_density > 0 else None
                    fabric_width_val = st.session_state.add_fabric_width if st.session_state.add_fabric_width and st.session_state.add_fabric_width > 0 else None
                    fabric_consumption_val = st.session_state.add_fabric_consumption if st.session_state.add_fabric_consumption and st.session_state.add_fabric_consumption > 0 else None
                    price_val = st.session_state.add_price if st.session_state.add_price and st.session_state.add_price > 0 else None
                    cost_val = st.session_state.add_cost if st.session_state.add_cost and st.session_state.add_cost > 0 else None

                    sku = generate_sku(st.session_state.add_category, db)
                    new_product = Product(
                        sku=sku,
                        name=st.session_state.add_name,
                        category=st.session_state.add_category,
                        fabric_type=fabric_type,
                        density=density_val,
                        fabric_width=fabric_width_val,
                        fabric_consumption=fabric_consumption_val,
                        price=price_val,
                        cost=cost_val,
                        is_active=st.session_state.add_is_active,
                        description=st.session_state.add_description
                    )
                    db.add(new_product)
                    db.flush()
                    for item in st.session_state.add_temp_sizes:
                        db.add(ProductVariant(product_id=new_product.id, size=item["size"], quantity=item["quantity"]))
                    db.commit()
                    st.success(f"Изделие '{st.session_state.add_name}' добавлено. Артикул: {sku}")
                    st.session_state.reset_add_form = True
                    st.rerun()
    db.close()

# =============================================================================
# РАЗДЕЛ: ЗАКАЗЫ
# =============================================================================
elif page == "Заказы":
    st.header("Управление заказами")
    db = next(get_db())
    products = db.query(Product).all()
    product_options = {f"{p.sku} - {p.name}": p.id for p in products}
    product_names = list(product_options.keys())

    with st.expander("Создать новый заказ", expanded=False):
        with st.form("add_order_form"):
            if product_options:
                selected_product = st.selectbox("Выберите изделие", options=product_names, key="order_product")
                product_id = product_options[selected_product]
                product_obj = db.query(Product).filter(Product.id == product_id).first()
                default_price = product_obj.price if product_obj and product_obj.price else 0.0
                default_cost = product_obj.cost if product_obj and product_obj.cost else 0.0
            else:
                st.warning("Сначала добавьте хотя бы один продукт.")
                product_id = None
                default_price = 0.0
                default_cost = 0.0

            client_name = st.text_input("Клиент (название)", placeholder="Введите имя клиента")
            quantity = st.number_input("Количество", min_value=0.0, step=1.0, value=1.0)
            unit_price = st.number_input("Цена за единицу (руб)", min_value=0.0, step=1.0, value=default_price)
            prepayment = st.number_input("Предоплата (руб)", min_value=0.0, step=1.0, value=0.0)
            planned_cost = st.number_input("Плановая себестоимость (руб)", min_value=0.0, step=1.0,
                                           value=default_cost * quantity if default_cost else 0.0)
            order_date = st.date_input("Дата заказа", value=datetime.now().date())
            delivery_date = st.date_input("Плановая дата доставки", value=None)
            status = st.selectbox("Статус", STATUS_OPTIONS, index=0)
            comment = st.text_area("Комментарий")

            if st.form_submit_button("Сохранить заказ"):
                if not product_id:
                    st.error("Выберите продукт.")
                elif not client_name.strip():
                    st.error("Укажите клиента.")
                elif quantity <= 0:
                    st.error("Количество должно быть больше 0.")
                else:
                    client_id = get_or_create_client(client_name, db)
                    total_amount = quantity * unit_price
                    new_order = Order(
                        product_id=product_id,
                        client_id=client_id,
                        quantity=quantity,
                        unit_price=unit_price,
                        total_amount=total_amount,
                        prepayment=prepayment,
                        paid_amount=0.0,
                        planned_cost=planned_cost,
                        actual_cost=None,
                        order_date=datetime.combine(order_date, datetime.min.time()),
                        delivery_date=datetime.combine(delivery_date, datetime.min.time()) if delivery_date else None,
                        status=status,
                        comment=comment
                    )
                    db.add(new_order)
                    db.commit()
                    st.success(f"Заказ #{new_order.id} создан для клиента '{client_name}'.")
                    st.rerun()

    orders = db.query(Order).all()
    if orders:
        data = []
        for o in orders:
            product = db.query(Product).filter(Product.id == o.product_id).first()
            product_name = f"{product.sku} - {product.name}" if product else "Неизвестно"
            client = db.query(Counterparty).filter(Counterparty.id == o.client_id).first()
            client_name = client.name if client else "Неизвестно"
            data.append({
                "ID": o.id,
                "Клиент": client_name,
                "Изделие": product_name,
                "Кол-во": o.quantity,
                "Цена за шт": o.unit_price,
                "Сумма": o.total_amount,
                "Предоплата": o.prepayment,
                "Плановая себест.": o.planned_cost,
                "Статус": o.status,
                "Дата заказа": o.order_date.strftime("%d.%m.%Y") if o.order_date else "",
                "Дата доставки": o.delivery_date.strftime("%d.%m.%Y") if o.delivery_date else ""
            })
        st.dataframe(pd.DataFrame(data), width='stretch', hide_index=True)
    else:
        st.info("Нет заказов. Создайте первый заказ.")
    db.close()

# =============================================================================
# РАЗДЕЛ: КОНТРАГЕНТЫ (упрощённый справочник)
# =============================================================================
elif page == "Контрагенты":
    st.header("Справочник контрагентов (CRM)")
    db = next(get_db())
    counterparties = db.query(Counterparty).all()
    if counterparties:
        data = [{"ID": c.id, "Название": c.name, "Тип": c.type, "ИНН": c.inn or "", "Контакт": c.contact or ""} for c in counterparties]
        st.dataframe(pd.DataFrame(data), width='stretch', hide_index=True)
    else:
        st.info("Нет контрагентов. Они создаются автоматически при создании заказов.")

    with st.expander("Добавить контрагента вручную"):
        with st.form("add_counterparty"):
            name = st.text_input("Название*")
            ctype = st.selectbox("Тип", ["клиент", "поставщик", "банк", "прочее"], index=0)
            inn = st.text_input("ИНН")
            contact = st.text_input("Контакт")
            if st.form_submit_button("Сохранить"):
                if name:
                    db.add(Counterparty(name=name, type=ctype, inn=inn, contact=contact))
                    db.commit()
                    st.success("Контрагент добавлен.")
                    st.rerun()
                else:
                    st.error("Название обязательно.")
    db.close()

# =============================================================================
# РАЗДЕЛ: СЧЕТА
# =============================================================================
elif page == "Счета":
    st.header("Справочник счетов/касс")
    db = next(get_db())
    accounts = db.query(Account).all()
    if accounts:
        data = []
        for acc in accounts:
            balance = get_account_balance(acc.id, db)
            data.append({"ID": acc.id, "Название": acc.name, "Тип": acc.type, "Баланс": balance})
        st.dataframe(pd.DataFrame(data), width='stretch', hide_index=True)
    else:
        st.info("Нет счетов. Создайте первый.")

    with st.expander("Добавить счёт"):
        with st.form("add_account"):
            name = st.text_input("Название*")
            atype = st.selectbox("Тип", ["расчетный", "касса", "электронный"], index=0)
            if st.form_submit_button("Сохранить"):
                if name:
                    db.add(Account(name=name, type=atype, balance=0.0))
                    db.commit()
                    st.success("Счёт добавлен.")
                    st.rerun()
                else:
                    st.error("Название обязательно.")
    db.close()

# =============================================================================
# РАЗДЕЛ: СОТРУДНИКИ
# =============================================================================
elif page == "Сотрудники":
    st.header("Справочник сотрудников")
    db = next(get_db())
    employees = db.query(Employee).all()
    if employees:
        data = [{"ID": e.id, "ФИО": e.name, "Должность": e.role} for e in employees]
        st.dataframe(pd.DataFrame(data), width='stretch', hide_index=True)
    else:
        st.info("Нет сотрудников.")

    with st.expander("Добавить сотрудника"):
        with st.form("add_employee"):
            name = st.text_input("ФИО*")
            role = st.text_input("Должность*")
            if st.form_submit_button("Сохранить"):
                if name and role:
                    db.add(Employee(name=name, role=role))
                    db.commit()
                    st.success("Сотрудник добавлен.")
                    st.rerun()
                else:
                    st.error("Все поля обязательны.")
    db.close()

# =============================================================================
# РАЗДЕЛ: ФОНДЫ
# =============================================================================
elif page == "Фонды":
    st.header("Настройка фондов распределения прибыли")
    db = next(get_db())
    funds = db.query(Fund).all()
    if funds:
        data = [{"ID": f.id, "Название": f.name, "Описание": f.description or "", "Процент": f.distribution_percent, "Активен": "Да" if f.is_active else "Нет"} for f in funds]
        st.dataframe(pd.DataFrame(data), width='stretch', hide_index=True)
    else:
        st.info("Фонды не настроены.")

    with st.expander("Добавить фонд"):
        with st.form("add_fund"):
            name = st.text_input("Название*")
            desc = st.text_area("Описание")
            percent = st.number_input("Процент от операционной прибыли", min_value=0.0, max_value=100.0, step=0.5, value=10.0)
            active = st.checkbox("Активен", value=True)
            if st.form_submit_button("Сохранить"):
                if name:
                    db.add(Fund(name=name, description=desc, distribution_percent=percent, is_active=active))
                    db.commit()
                    st.success("Фонд добавлен.")
                    st.rerun()
                else:
                    st.error("Название обязательно.")
    db.close()

# =============================================================================
# РАЗДЕЛ: ОПЕРАЦИИ (финансовые)
# =============================================================================
elif page == "Операции":
    st.header("Финансовые операции")
    db = next(get_db())

    # Выбор счёта
    accounts = db.query(Account).all()
    account_options = {f"{a.name} ({a.type})": a.id for a in accounts}
    account_names = list(account_options.keys())

    # Выбор заказа (опционально)
    orders = db.query(Order).all()
    order_options = {f"Заказ #{o.id} - {o.id}": o.id for o in orders}
    order_names = list(order_options.keys())

    with st.expander("Добавить операцию"):
        with st.form("add_operation"):
            op_type = st.selectbox("Тип", ["приход", "расход", "перевод"], index=0)
            amount = st.number_input("Сумма", min_value=0.0, step=1.0)
            category = st.text_input("Категория (например, ткань, аренда, оплата клиента)")
            account_id = st.selectbox("Счёт", account_names) if account_names else None
            order_id = st.selectbox("Привязать к заказу (опционально)", ["Без заказа"] + order_names) if order_names else "Без заказа"
            counterparty_id = None  # упрощённо
            description = st.text_area("Описание")
            date = st.date_input("Дата", value=datetime.now().date())

            if st.form_submit_button("Сохранить"):
                if account_id and amount > 0 and category:
                    acc_id = account_options[account_id]
                    ord_id = None if order_id == "Без заказа" else order_options[order_id] if order_id else None
                    new_op = Operation(
                        date=datetime.combine(date, datetime.min.time()),
                        type=op_type,
                        amount=amount,
                        category=category,
                        account_id=acc_id,
                        order_id=ord_id,
                        counterparty_id=None,
                        description=description
                    )
                    db.add(new_op)
                    db.commit()
                    st.success("Операция добавлена.")
                    st.rerun()
                else:
                    st.error("Заполните все обязательные поля.")

    # Список операций
    ops = db.query(Operation).order_by(Operation.date.desc()).all()
    if ops:
        data = []
        for op in ops:
            acc = db.query(Account).filter(Account.id == op.account_id).first()
            acc_name = acc.name if acc else "Неизвестно"
            order = db.query(Order).filter(Order.id == op.order_id).first() if op.order_id else None
            order_str = f"Заказ #{order.id}" if order else "—"
            data.append({
                "Дата": op.date.strftime("%d.%m.%Y"),
                "Тип": op.type,
                "Сумма": op.amount,
                "Категория": op.category,
                "Счёт": acc_name,
                "Заказ": order_str,
                "Описание": op.description or ""
            })
        st.dataframe(pd.DataFrame(data), width='stretch', hide_index=True)
    else:
        st.info("Нет операций.")
    db.close()

# =============================================================================
# РАЗДЕЛ: ПРОИЗВОДСТВЕННЫЕ ОПЕРАЦИИ
# =============================================================================
elif page == "Производство":
    st.header("Производственные операции")
    db = next(get_db())

    orders = db.query(Order).all()
    order_options = {f"Заказ #{o.id}": o.id for o in orders}
    order_names = list(order_options.keys())

    products = db.query(Product).all()
    product_options = {f"{p.sku} - {p.name}": p.id for p in products}
    product_names = list(product_options.keys())

    employees = db.query(Employee).all()
    employee_options = {f"{e.name} ({e.role})": e.id for e in employees}
    employee_names = list(employee_options.keys())

    with st.expander("Добавить производственную операцию"):
        with st.form("add_production_op"):
            order_id = st.selectbox("Заказ", order_names) if order_names else None
            op_type = st.selectbox("Тип операции", ["расход материала", "сдельная оплата", "брак", "переделка"], index=0)
            product_id = st.selectbox("Материал (продукт)", product_names) if product_names else None
            material_amount = st.number_input("Количество материала", min_value=0.0, step=0.1)
            unit_price = st.number_input("Цена за единицу", min_value=0.0, step=0.1)
            total_cost = st.number_input("Общая стоимость (руб)", min_value=0.0, step=1.0)
            employee_id = st.selectbox("Сотрудник (опционально)", ["Не указан"] + employee_names) if employee_names else "Не указан"
            description = st.text_area("Описание")
            date = st.date_input("Дата", value=datetime.now().date())

            if st.form_submit_button("Сохранить"):
                if order_id and product_id and total_cost > 0:
                    ord_id = order_options[order_id]
                    prod_id = product_options[product_id]
                    emp_id = employee_options[employee_id] if employee_id != "Не указан" and employee_id else None
                    new_op = ProductionOperation(
                        order_id=ord_id,
                        date=datetime.combine(date, datetime.min.time()),
                        operation_type=op_type,
                        product_id=prod_id,
                        material_amount=material_amount if material_amount > 0 else None,
                        unit_price=unit_price if unit_price > 0 else None,
                        total_cost=total_cost,
                        employee_id=emp_id,
                        description=description
                    )
                    db.add(new_op)
                    db.commit()
                    st.success("Производственная операция добавлена.")
                    st.rerun()
                else:
                    st.error("Заполните обязательные поля: заказ, материал, стоимость.")

    # Список производственных операций
    prod_ops = db.query(ProductionOperation).order_by(ProductionOperation.date.desc()).all()
    if prod_ops:
        data = []
        for op in prod_ops:
            order = db.query(Order).filter(Order.id == op.order_id).first()
            order_str = f"Заказ #{order.id}" if order else "—"
            product = db.query(Product).filter(Product.id == op.product_id).first()
            product_str = f"{product.sku} - {product.name}" if product else "—"
            employee = db.query(Employee).filter(Employee.id == op.employee_id).first() if op.employee_id else None
            emp_str = employee.name if employee else "—"
            data.append({
                "Дата": op.date.strftime("%d.%m.%Y"),
                "Заказ": order_str,
                "Тип": op.operation_type,
                "Материал": product_str,
                "Кол-во": op.material_amount or "",
                "Цена за шт": op.unit_price or "",
                "Стоимость": op.total_cost,
                "Сотрудник": emp_str,
                "Описание": op.description or ""
            })
        st.dataframe(pd.DataFrame(data), width='stretch', hide_index=True)
    else:
        st.info("Нет производственных операций.")
    db.close()

# =============================================================================
# РАЗДЕЛ: ОТЧЁТЫ
# =============================================================================
elif page == "Отчёты":
    st.header("Отчёты")
    db = next(get_db())

    # Выбор периода
    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("Дата начала", value=datetime.now().replace(day=1).date())
    with col2:
        end_date = st.date_input("Дата конца", value=datetime.now().date())

    # --- ДДС ---
    st.subheader("Движение денежных средств (ДДС)")
    ops = db.query(Operation).filter(Operation.date >= datetime.combine(start_date, datetime.min.time()),
                                     Operation.date <= datetime.combine(end_date, datetime.max.time())).all()
    if ops:
        df_ops = pd.DataFrame([{
            "Дата": o.date.strftime("%d.%m.%Y"),
            "Тип": o.type,
            "Сумма": o.amount,
            "Категория": o.category,
            "Счёт": db.query(Account).filter(Account.id == o.account_id).first().name if o.account_id else "—"
        } for o in ops])
        st.dataframe(df_ops, width='stretch', hide_index=True)
        # Группировка по категориям
        grouped = df_ops.groupby(["Тип", "Категория"])["Сумма"].sum().reset_index()
        st.write("Итоги по категориям:")
        st.dataframe(grouped, width='stretch', hide_index=True)
    else:
        st.info("Нет операций за выбранный период.")

    # --- P&L ---
    st.subheader("Прибыли и убытки (P&L)")
    # Выручка: сумма завершённых заказов (total_amount) за период (по дате заказа)
    orders_completed = db.query(Order).filter(Order.status == "завершён",
                                             Order.order_date >= datetime.combine(start_date, datetime.min.time()),
                                             Order.order_date <= datetime.combine(end_date, datetime.max.time())).all()
    revenue = sum(o.total_amount for o in orders_completed)
    # Себестоимость: сумма производственных операций по этим заказам
    order_ids = [o.id for o in orders_completed]
    prod_ops = db.query(ProductionOperation).filter(ProductionOperation.order_id.in_(order_ids)).all()
    cogs = sum(op.total_cost for op in prod_ops)
    gross_profit = revenue - cogs

    # Постоянные расходы: операции с категориями "аренда", "налоги", "эквайринг" и т.п. за период
    fixed_expenses = db.query(Operation).filter(
        Operation.type == "расход",
        Operation.category.in_(["аренда", "налоги", "эквайринг", "коммунальные", "офис"]),
        Operation.date >= datetime.combine(start_date, datetime.min.time()),
        Operation.date <= datetime.combine(end_date, datetime.max.time())
    ).all()
    fixed_sum = sum(op.amount for op in fixed_expenses)
    operating_profit = gross_profit - fixed_sum

    st.metric("Выручка", f"{revenue:,.2f} руб.")
    st.metric("Себестоимость (COGS)", f"{cogs:,.2f} руб.")
    st.metric("Валовая прибыль", f"{gross_profit:,.2f} руб.")
    st.metric("Постоянные расходы", f"{fixed_sum:,.2f} руб.")
    st.metric("Операционная прибыль", f"{operating_profit:,.2f} руб.")

    # --- Заказы с маржинальностью ---
    st.subheader("Детализация заказов")
    if orders_completed:
        data = []
        for o in orders_completed:
            prod = db.query(Product).filter(Product.id == o.product_id).first()
            actual_cost = db.query(ProductionOperation).filter(ProductionOperation.order_id == o.id).with_entities(db.func.sum(ProductionOperation.total_cost)).scalar() or 0.0
            margin = o.total_amount - actual_cost
            data.append({
                "Заказ #": o.id,
                "Клиент": db.query(Counterparty).filter(Counterparty.id == o.client_id).first().name,
                "Кол-во": o.quantity,
                "Выручка": o.total_amount,
                "Плановая себест.": o.planned_cost,
                "Факт. себест.": actual_cost,
                "Маржинальность": margin,
                "Статус": o.status
            })
        st.dataframe(pd.DataFrame(data), width='stretch', hide_index=True)
    else:
        st.info("Нет завершённых заказов в выбранный период.")

    db.close()

# =============================================================================
# РАЗДЕЛ: ДАШБОРД
# =============================================================================
elif page == "Дашборд":
    st.header("Дашборд ключевых показателей")
    db = next(get_db())

    # Остаток денег: сумма балансов всех счетов
    accounts = db.query(Account).all()
    total_balance = sum(get_account_balance(acc.id, db) for acc in accounts)

    # Выручка за месяц (текущий месяц)
    now = datetime.now()
    start_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    end_month = (now.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    orders_month = db.query(Order).filter(Order.status == "завершён",
                                          Order.order_date >= start_month,
                                          Order.order_date <= end_month).all()
    revenue_month = sum(o.total_amount for o in orders_month)

    # Расходы за месяц (финансовые операции типа "расход")
    expenses_month = db.query(Operation).filter(Operation.type == "расход",
                                                Operation.date >= start_month,
                                                Operation.date <= end_month).all()
    expenses_sum = sum(op.amount for op in expenses_month)

    # Операционная прибыль за месяц (упрощённо)
    profit_month = revenue_month - expenses_sum

    # Дебиторка: сумма неоплаченных заказов (статус "в работе" и "завершён", но paid_amount < total_amount)
    unpaid_orders = db.query(Order).filter(Order.status.in_(["в работе", "завершён"]), Order.total_amount > Order.paid_amount).all()
    receivables = sum(o.total_amount - o.paid_amount for o in unpaid_orders)

    # Кредиторка: сумма обязательств (Liability) с остатком
    liabilities = db.query(Liability).filter(Liability.is_active == True).all()
    payables = sum(l.remaining_amount for l in liabilities)

    # Ближайшие платежи (из обязательств)
    today = datetime.now().date()
    upcoming = db.query(Liability).filter(Liability.next_payment_date >= today, Liability.next_payment_date <= today + timedelta(days=30)).all()
    upcoming_payments = sum(l.next_payment_amount for l in upcoming if l.next_payment_amount)

    # Отображение карточек
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Остаток денег", f"{total_balance:,.0f} руб.")
    col2.metric("Выручка за месяц", f"{revenue_month:,.0f} руб.")
    col3.metric("Расходы за месяц", f"{expenses_sum:,.0f} руб.")
    col4.metric("Прибыль за месяц", f"{profit_month:,.0f} руб.")

    col5, col6, col7, col8 = st.columns(4)
    col5.metric("Дебиторская задолженность", f"{receivables:,.0f} руб.")
    col6.metric("Кредиторская задолженность", f"{payables:,.0f} руб.")
    col7.metric("Ближайшие платежи (30 дней)", f"{upcoming_payments:,.0f} руб.")
    col8.metric("Кол-во заказов в работе", db.query(Order).filter(Order.status == "в работе").count())

    # График динамики остатка денег (по дням за последние 30 дней)
    st.subheader("Динамика остатка денег (за 30 дней)")
    end = datetime.now()
    start = end - timedelta(days=30)
    ops = db.query(Operation).filter(Operation.date >= start, Operation.date <= end).order_by(Operation.date).all()
    if ops:
        dates = []
        balances = []
        balance = 0.0
        for op in ops:
            if op.type == "приход":
                balance += op.amount
            elif op.type == "расход":
                balance -= op.amount
            # переводы упрощённо
            dates.append(op.date.strftime("%d.%m"))
            balances.append(balance)
        fig = px.line(x=dates, y=balances, title="Остаток денег по дням")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Нет данных для графика.")

    # Предупреждения
    st.subheader("Предупреждения")
    if total_balance < 0:
        st.error("⚠️ Остаток денег отрицательный!")
    if upcoming_payments > total_balance:
        st.warning("⚠️ Ближайшие платежи превышают остаток денег.")
    if receivables > total_balance * 0.5:
        st.warning("⚠️ Дебиторская задолженность превышает 50% остатка денег.")
    if not any([total_balance > 0, revenue_month > 0, profit_month > 0]):
        st.info("Все показатели в норме.")

    db.close()

else:
    st.info("Выберите раздел в меню слева.")