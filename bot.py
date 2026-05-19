import asyncio
import sqlite3
import uuid
from datetime import datetime
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
import pandas as pd
import matplotlib.pyplot as plt

TOKEN = "8701243822:AAHZngWbPtqGRZ8Xod6gjk7pjux4C5BKD0o"
ADMIN_IDS = [977427589]

bot = Bot(token=TOKEN)
dp = Dispatcher()

# База данных
conn = sqlite3.connect("poll.db")
cursor = conn.cursor()
cursor.execute("""
CREATE TABLE IF NOT EXISTS responses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT,
    role TEXT,
    question_id INTEGER,
    question_text TEXT,
    score INTEGER,
    timestamp TEXT
)
""")
cursor.execute("""
CREATE TABLE IF NOT EXISTS poll_status (
    is_active INTEGER,
    start_date TEXT
)
""")
conn.commit()

# Включаем опрос по умолчанию
cursor.execute("SELECT * FROM poll_status")
if not cursor.fetchone():
    cursor.execute("INSERT INTO poll_status (is_active, start_date) VALUES (1, ?)", (datetime.now().isoformat(),))
    conn.commit()

# ================= ВОПРОСЫ =================
# Формат: (номер, текст_вопроса, шкала, категория)
# категория: common, specialist, manager
# шкала: 1_5 или 0_10
QUESTIONS = [
    (1, "Как вы оцениваете организацию вашего рабочего процесса?", "1_5", "common"),
    (2, "Своевременно ли вы получаете необходимую информацию?", "1_5", "common"),
    (3, "Как вы оцениваете атмосферу в коллективе?", "1_5", "common"),
    (4, "Оцените ваши физические условия труда (освещение, температура, шум)", "1_5", "common"),
    (5, "Насколько вы удовлетворены социальными гарантиями? (отпуск, больничный)", "1_5", "common"),
    (6, "В целом, насколько вы удовлетворены своей работой?", "1_5", "common"),
    (7, "Порекомендуете ли вы организацию как место работы друзьям?", "0_10", "common"),
    (8, "Оцените вашу активность в социальных инициативах (субботники, спорт)", "1_5", "common"),
    (9, "Оцените уровень трудовой дисциплины в вашем подразделении", "1_5", "common"),
    (10, "Насколько качественно и в срок выполняются поставленные задачи?", "1_5", "common"),
    (11, "Насколько активно вы используете новую информацию и инструкции?", "1_5", "common"),
    (12, "Оцените оснащённость вашего рабочего места техникой и ПО", "1_5", "common"),
    (13, "Насколько ваше образование соответствует требованиям должности?", "1_5", "common"),
    (14, "Справедливо ли оцениваются результаты вашего труда?", "1_5", "specialist"),
    (15, "Насколько вы можете влиять на решения по вашей работе?", "1_5", "specialist"),
    (16, "Оцените поддержку и обратную связь от руководителя", "1_5", "specialist"),
    (17, "Оцените вашу рабочую нагрузку", "1_5", "specialist"),
    (18, "Справедливо ли оценивается работа вашего подразделения?", "1_5", "manager"),
    (19, "Насколько вы вовлечены в стратегические решения?", "1_5", "manager"),
    (20, "Оцените уровень текучести кадров в подразделении", "1_5", "manager"),
    (21, "Насколько сотрудники готовы к изменениям?", "1_5", "manager"),
    (22, "Оцените уровень конфликтности в подразделении", "1_5", "manager"),
    (23, "Насколько вы довольны обратной связью от подчинённых?", "1_5", "manager"),
    (24, "Как часто сотрудники предлагают идеи по улучшению?", "1_5", "manager"),
    (25, "Оцените коммуникацию между отделами", "1_5", "manager"),
    (26, "Оцените уровень доверия с подчинёнными", "1_5", "manager"),
]

user_data = {}

# Клавиатуры
role_kb = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="Руководитель"), KeyboardButton(text="Специалист")]],
    resize_keyboard=True
)

def get_scale_kb_1_5():
    buttons = [[KeyboardButton(text=str(i)) for i in range(1, 6)]]
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)

def get_scale_kb_0_10():
    buttons = [[KeyboardButton(text=str(i)) for i in range(0, 11)]]
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)

def get_questions_for_role(role):
    filtered = []
    for q in QUESTIONS:
        if q[3] == "common":
            filtered.append(q)
        elif q[3] == "specialist" and role == "specialist":
            filtered.append(q)
        elif q[3] == "manager" and role == "manager":
            filtered.append(q)
    return filtered

def get_poll_active():
    cursor.execute("SELECT is_active FROM poll_status")
    return cursor.fetchone()[0] == 1

@dp.message(Command("start"))
async def start(message: types.Message):
    if not get_poll_active():
        await message.answer("Опрос временно неактивен. Дождитесь запуска администратором.")
        return
    user_data[message.from_user.id] = {
        "step": "role",
        "session_id": str(uuid.uuid4())
    }
    await message.answer(
        "🌸 Добро пожаловать в анонимный опрос!\n\nВыберите вашу роль:",
        reply_markup=role_kb
    )

@dp.message(lambda msg: user_data.get(msg.from_user.id, {}).get("step") == "role")
async def choose_role(message: types.Message):
    if message.text not in ["Руководитель", "Специалист"]:
        await message.answer("Пожалуйста, нажмите на кнопку.")
        return
    
    role_eng = "manager" if message.text == "Руководитель" else "specialist"
    user_data[message.from_user.id]["role"] = role_eng
    user_data[message.from_user.id]["step"] = "question"
    user_data[message.from_user.id]["q_index"] = 0
    user_data[message.from_user.id]["questions"] = get_questions_for_role(role_eng)
    
    await message.answer(f"✅ Вы выбрали: {message.text}\n\n📋 Начинаем опрос...", reply_markup=ReplyKeyboardRemove())
    await ask_question(message)

async def ask_question(message: types.Message):
    data = user_data[message.from_user.id]
    idx = data["q_index"]
    questions = data["questions"]
    
    if idx >= len(questions):
        await message.answer(
            "🎉 Спасибо за участие! Ваши ответы сохранены анонимно.\n"
            "Результаты помогут улучшить работу организации."
        )
        user_data.pop(message.from_user.id, None)
        return
    
    q_id, q_text, scale, _ = questions[idx]
    data["current_q_id"] = q_id
    data["current_q_text"] = q_text
    data["current_scale"] = scale
    
    kb = get_scale_kb_1_5() if scale == "1_5" else get_scale_kb_0_10()
    
    await message.answer(
        f"📋 Вопрос {idx+1} из {len(questions)}:\n\n{q_text}\n\n👇 Нажмите на нужную цифру:",
        reply_markup=kb
    )

@dp.message(lambda msg: user_data.get(msg.from_user.id, {}).get("step") == "question")
async def handle_answer(message: types.Message):
    data = user_data[message.from_user.id]
    
    if not message.text.isdigit():
        await message.answer("Пожалуйста, нажмите на кнопку с цифрой.")
        return
    
    score = int(message.text)
    scale = data["current_scale"]
    
    if scale == "1_5" and not (1 <= score <= 5):
        await message.answer("Пожалуйста, нажмите цифру от 1 до 5.")
        return
    if scale == "0_10" and not (0 <= score <= 10):
        await message.answer("Пожалуйста, нажмите цифру от 0 до 10.")
        return
    
    cursor.execute(
        "INSERT INTO responses (session_id, role, question_id, question_text, score, timestamp) VALUES (?,?,?,?,?,?)",
        (data["session_id"], data["role"], data["current_q_id"], data["current_q_text"], score, datetime.now().isoformat())
    )
    conn.commit()
    
    data["q_index"] += 1
    await ask_question(message)

# ================= АДМИНИСТРАТОРСКИЕ КОМАНДЫ =================
def is_admin(uid):
    return uid in ADMIN_IDS

@dp.message(Command("status"))
async def status_cmd(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("Нет доступа.")
        return
    cursor.execute("SELECT COUNT(DISTINCT session_id), role FROM responses GROUP BY role")
    rows = cursor.fetchall()
    total = sum(r[0] for r in rows)
    text = f"📊 Статистика опроса\n✅ Завершили: {total}\n"
    for count, role in rows:
        role_name = "Руководители" if role == "manager" else "Специалисты"
        text += f"   - {role_name}: {count}\n"
    await message.answer(text)

@dp.message(Command("results"))
async def results_cmd(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Нет доступа к этой команде.")
        return
    
    # Получаем средние оценки отдельно для специалистов и руководителей
    cursor.execute("""
        SELECT role, question_id, question_text, AVG(score) 
        FROM responses 
        WHERE score IS NOT NULL 
        GROUP BY role, question_id
        ORDER BY role, question_id
    """)
    rows = cursor.fetchall()
    
    if not rows:
        await message.answer("📭 Нет данных для отображения. Пройдите опрос сначала.")
        return
    
    # Разделяем на специалистов и руководителей
    specialist_scores = []
    manager_scores = []
    
    for row in rows:
        if row[0] == "specialist":
            specialist_scores.append((row[1], row[2], row[3]))
        else:
            manager_scores.append((row[1], row[2], row[3]))
    
    # Формируем красивый отчёт
    report = "📊 **РЕЗУЛЬТАТЫ ОПРОСА**\n\n"
    report += f"📅 Дата формирования: {datetime.now().strftime('%d.%m.%Y %H:%M')}\n"
    report += "━" * 30 + "\n\n"
    
    # Специалисты
    report += "👩‍💻 **СПЕЦИАЛИСТЫ**\n"
    report += "─" * 25 + "\n"
    if specialist_scores:
        total = 0
        for q_id, q_text, score in specialist_scores:
            # Ограничиваем длину текста вопроса
            short_text = q_text[:45] + "..." if len(q_text) > 45 else q_text
            report += f"📌 {short_text}\n"
            report += f"   ➤ Средняя оценка: **{score:.2f}** / 5\n\n"
            total += score
        avg_total = total / len(specialist_scores)
        report += f"📈 **Общий индекс специалистов:** {avg_total:.2f} / 5\n"
    else:
        report += "Нет данных\n"
    
    report += "\n" + "━" * 30 + "\n\n"
    
    # Руководители
    report += "👔 **РУКОВОДИТЕЛИ**\n"
    report += "─" * 25 + "\n"
    if manager_scores:
        total = 0
        for q_id, q_text, score in manager_scores:
            short_text = q_text[:45] + "..." if len(q_text) > 45 else q_text
            report += f"📌 {short_text}\n"
            report += f"   ➤ Средняя оценка: **{score:.2f}** / 5\n\n"
            total += score
        avg_total = total / len(manager_scores)
        report += f"📈 **Общий индекс руководителей:** {avg_total:.2f} / 5\n"
    else:
        report += "Нет данных\n"
    
    report += "\n" + "━" * 30 + "\n\n"
    
    # Сравнение
    if specialist_scores and manager_scores:
        s_avg = sum(s[2] for s in specialist_scores) / len(specialist_scores)
        m_avg = sum(m[2] for m in manager_scores) / len(manager_scores)
        report += "🔄 **СРАВНЕНИЕ**\n"
        report += "─" * 25 + "\n"
        report += f"👩‍💻 Специалисты: {s_avg:.2f} / 5\n"
        report += f"👔 Руководители: {m_avg:.2f} / 5\n"
        
        if s_avg > m_avg:
            report += f"\n✨ Специалисты оценивают ситуацию **выше** руководителей на {s_avg - m_avg:.2f} балла."
        elif m_avg > s_avg:
            report += f"\n✨ Руководители оценивают ситуацию **выше** специалистов на {m_avg - s_avg:.2f} балла."
        else:
            report += "\n✨ Оценки специалистов и руководителей совпадают."
    
    await message.answer(report, parse_mode="Markdown")

@dp.message(Command("report"))
async def report_cmd(message: types.Message):
    if not is_admin(message.from_user.id):
        return
    
    await message.answer("📊 Формирую подробный отчёт с рекомендациями... Подождите 5–10 секунд.")
    
    # 1. Получаем все ответы
    df_full = pd.read_sql_query("SELECT session_id, role, question_id, question_text, score FROM responses WHERE score IS NOT NULL", conn)
    
    if df_full.empty:
        await message.answer("Нет данных для отчёта.")
        return
    
    # 2. Определяем соответствие вопросов индексам
    index_mapping = {
        1: "ESI", 2: "ESI", 3: "TCI", 4: "WEI", 5: "ESI", 6: "ESI",
        7: "eNPS", 8: "CSEI", 9: "TCI", 10: "PDI", 11: "TCI", 12: "WEI",
        13: "PDI", 14: "PDI", 15: "PDI", 16: "TCI", 17: "WEI",
        18: "PDI", 19: "PDI", 20: "TCI", 21: "TCI", 22: "TCI",
        23: "TCI", 24: "TCI", 25: "TCI", 26: "TCI"
    }
    
    df_full["index_type"] = df_full["question_id"].map(index_mapping)
    
    # 3. Функция интерпретации индекса
    def interpret_index(index_name, value):
        if index_name == "eNPS":
            if value >= 50:
                return "Отличный уровень лояльности (eNPS ≥ 50)"
            elif value >= 30:
                return "Хороший уровень лояльности (eNPS 30–49)"
            elif value >= 10:
                return "Средний уровень лояльности (eNPS 10–29)"
            elif value >= 0:
                return "Низкий уровень лояльности (eNPS 0–9)"
            else:
                return "Критический уровень лояльности (eNPS < 0)"
        else:
            if value >= 4.5:
                return "Очень высокий показатель (4.5–5.0)"
            elif value >= 4.0:
                return "Высокий показатель (4.0–4.49)"
            elif value >= 3.0:
                return "Средний показатель (3.0–3.99)"
            elif value >= 2.0:
                return "Низкий показатель (2.0–2.99)"
            else:
                return "Критический показатель (1.0–1.99)"
    
    # 4. Функция рекомендаций для индекса
    def get_recommendation(index_name, value, role_name):
        recommendations = {
            "ESI": {
                "high": "✅ Сохранять и поддерживать текущий уровень удовлетворённости. Регулярно собирать обратную связь.",
                "medium": "⚠️ Провести анализ ключевых факторов недовольства. Организовать встречи с сотрудниками.",
                "low": "🔴 Срочно пересмотреть систему мотивации, условия труда и коммуникацию с персоналом."
            },
            "eNPS": {
                "high": "✅ Продолжать укреплять HR-бренд. Использовать сотрудников как амбассадоров компании.",
                "medium": "⚠️ Улучшить работу с критиками. Провести анонимные опросы о причинах нелояльности.",
                "low": "🔴 Критическая ситуация. Требуется полный аудит кадровой политики и срочные изменения."
            },
            "WEI": {
                "high": "✅ Поддерживать высокий стандарт рабочей среды. Регулярно обновлять оборудование.",
                "medium": "⚠️ Модернизировать рабочие места, улучшить освещение и эргономику.",
                "low": "🔴 Срочная модернизация всей инфраструктуры. Инвестиции в комфорт сотрудников."
            },
            "TCI": {
                "high": "✅ Сохранять командный дух. Развивать корпоративные мероприятия и тимбилдинг.",
                "medium": "⚠️ Работать над снижением конфликтности. Проводить тренинги по коммуникации.",
                "low": "🔴 Серьёзные проблемы в коллективе. Требуется вмешательство психолога или HR-службы."
            },
            "PDI": {
                "high": "✅ Развивать программы обучения и наставничества. Поддерживать карьерные треки.",
                "medium": "⚠️ Расширить возможности обучения. Чётче транслировать критерии оценки труда.",
                "low": "🔴 Срочно внедрить систему оценки и развития персонала. Инвестиции в обучение."
            },
            "CSEI": {
                "high": "✅ Продолжать и развивать социальные инициативы. Поощрять волонтёрство.",
                "medium": "⚠️ Активизировать вовлечение сотрудников. Анонсировать предстоящие мероприятия.",
                "low": "🔴 Создать программу социальной активности с нуля. Начать с малых инициатив."
            }
        }
        
        if index_name == "eNPS":
            if value >= 30:
                level = "high"
            elif value >= 10:
                level = "medium"
            else:
                level = "low"
        else:
            if value >= 4.0:
                level = "high"
            elif value >= 3.0:
                level = "medium"
            else:
                level = "low"
        
        return recommendations.get(index_name, {}).get(level, "Провести дополнительный анализ ситуации.")
    
    # 5. Расчёт индексов отдельно для руководителей и специалистов
    results = []
    recommendations_list = []
    
    for role, role_name in [("manager", "Руководители"), ("specialist", "Специалисты")]:
        role_df = df_full[df_full["role"] == role]
        if role_df.empty:
            continue
        
        total_avg = round(role_df["score"].mean(), 2)
        
        index_values = {}
        interpretations = {}
        recs = {}
        
        for index_type in ["ESI", "eNPS", "WEI", "TCI", "PDI", "CSEI"]:
            index_df = role_df[role_df["index_type"] == index_type]
            if index_df.empty:
                index_values[index_type] = None
                interpretations[index_type] = "Нет данных"
                recs[index_type] = "Недостаточно данных для рекомендаций."
            else:
                if index_type == "eNPS":
                    scores = index_df["score"]
                    promoters = scores[scores >= 9].count()
                    detractors = scores[scores <= 6].count()
                    total_idx = scores.count()
                    if total_idx > 0:
                        enps = round(((promoters - detractors) / total_idx) * 100, 2)
                        index_values[index_type] = enps
                    else:
                        index_values[index_type] = 0
                else:
                    avg_score = round(index_df["score"].mean(), 2)
                    index_values[index_type] = avg_score
                
                interpretations[index_type] = interpret_index(index_type, index_values[index_type])
                recs[index_type] = get_recommendation(index_type, index_values[index_type], role_name)
        
        results.append({
            "Роль": role_name,
            "Общий индекс": total_avg,
            "ESI (удовлетворённость работой)": index_values["ESI"],
            "Интерпретация ESI": interpretations["ESI"],
            "eNPS (лояльность, %)": index_values["eNPS"],
            "Интерпретация eNPS": interpretations["eNPS"],
            "WEI (рабочая среда)": index_values["WEI"],
            "Интерпретация WEI": interpretations["WEI"],
            "TCI (сплочённость)": index_values["TCI"],
            "Интерпретация TCI": interpretations["TCI"],
            "PDI (проф. развитие)": index_values["PDI"],
            "Интерпретация PDI": interpretations["PDI"],
            "CSEI (вовлечённость)": index_values["CSEI"],
            "Интерпретация CSEI": interpretations["CSEI"],
        })
        
        # Рекомендации для отдельного листа
        for idx_name in ["ESI", "eNPS", "WEI", "TCI", "PDI", "CSEI"]:
            if index_values[idx_name] is not None:
                recommendations_list.append({
                    "Роль": role_name,
                    "Индекс": idx_name,
                    "Значение": index_values[idx_name],
                    "Уровень": interpretations[idx_name],
                    "Рекомендация": recs[idx_name]
                })
    
    # 6. Формируем Excel
    excel_file = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    
    with pd.ExcelWriter(excel_file, engine="openpyxl") as writer:
        # Лист 1: все ответы
        df_full.to_excel(writer, sheet_name="Все ответы", index=False)
        
        # Лист 2: индексы с интерпретацией
        df_indices = pd.DataFrame(results)
        df_indices.to_excel(writer, sheet_name="Индексы с выводами", index=False)
        
        # Лист 3: средние по вопросам
        avg_by_question = df_full.groupby(["role", "question_id", "question_text"])["score"].mean().reset_index()
        avg_by_question.rename(columns={"score": "средняя_оценка"}, inplace=True)
        avg_by_question.to_excel(writer, sheet_name="Средние по вопросам", index=False)
        
        # Лист 4: рекомендации по улучшению
        df_recs = pd.DataFrame(recommendations_list)
        df_recs.to_excel(writer, sheet_name="Рекомендации", index=False)
    
    # 7. Отправляем Excel
    from aiogram.types import FSInputFile
    document = FSInputFile(excel_file)
    await message.answer_document(document, caption="📎 Полный отчёт с интерпретацией и рекомендациями")
    
    # 8. Строим и отправляем графики (для каждого индекса)
    await message.answer("📊 Строю графики индексов...")
    
    for role, role_name in [("manager", "Руководители"), ("specialist", "Специалисты")]:
        role_df = df_full[df_full["role"] == role]
        if role_df.empty:
            continue
        
        # Группируем по индексам
        index_avg = role_df.groupby("index_type")["score"].mean().dropna()
        index_avg = index_avg[index_avg.index != "eNPS"]  # eNPS отдельно из-за другой шкалы
        index_avg = index_avg.sort_values()
        
        if index_avg.empty:
            continue
        
        plt.figure(figsize=(10, max(5, len(index_avg) * 0.4)))
        colors = ['#FFB6C1', '#FFC0CB', '#FF69B4', '#FF1493', '#DB7093', '#FFB6C1'][:len(index_avg)]
        bars = plt.barh(index_avg.index, index_avg.values, color=colors)
        
        # Добавляем значения на столбцы
        for bar, val in zip(bars, index_avg.values):
            plt.text(val + 0.05, bar.get_y() + bar.get_height()/2, f'{val:.2f}', va='center')
        
        plt.xlabel("Средняя оценка (1–5)")
        plt.title(f"Индексы социальной эффективности для {role_name}")
        plt.xlim(0, 5)
        plt.tight_layout()
        
        chart_file = f"{role}_indexes.png"
        plt.savefig(chart_file)
        plt.close()
        
        await message.answer_photo(open(chart_file, "rb"), caption=f"📊 Индексы для {role_name}")
    
    # 9. Отдельно строим eNPS
    await message.answer("📊 Строю график eNPS (лояльность)...")
    
    enps_data = []
    for role, role_name in [("manager", "Руководители"), ("specialist", "Специалисты")]:
        role_df = df_full[df_full["role"] == role]
        if role_df.empty:
            continue
        enps_df = role_df[role_df["index_type"] == "eNPS"]
        if not enps_df.empty:
            scores = enps_df["score"]
            promoters = (scores >= 9).sum()
            detractors = (scores <= 6).sum()
            total = len(scores)
            enps = round(((promoters - detractors) / total) * 100, 2) if total > 0 else 0
            enps_data.append({"Роль": role_name, "eNPS": enps})
    
    if enps_data:
        df_enps = pd.DataFrame(enps_data)
        plt.figure(figsize=(8, 5))
        colors_enps = ['#FF69B4', '#FFB6C1']
        bars = plt.bar(df_enps["Роль"], df_enps["eNPS"], color=colors_enps)
        for bar, val in zip(bars, df_enps["eNPS"]):
            plt.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1, f'{val}%', ha='center')
        plt.axhline(y=0, color='black', linestyle='-', linewidth=0.5)
        plt.ylabel("eNPS (%)")
        plt.title("Индекс лояльности (eNPS) по группам")
        plt.tight_layout()
        enps_file = "enps_chart.png"
        plt.savefig(enps_file)
        plt.close()
        await message.answer_photo(open(enps_file, "rb"), caption="📈 Индекс лояльности eNPS")
    
    await message.answer("✅ Полный отчёт готов! В Excel есть лист «Рекомендации».")

@dp.message(Command("endpoll"))
async def endpoll_cmd(message: types.Message):
    if not is_admin(message.from_user.id):
        return
    cursor.execute("UPDATE poll_status SET is_active=0")
    conn.commit()
    await message.answer("⏹️ Опрос завершён.")

async def main():
    print("🌸 Бот запущен! Полная версия")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())