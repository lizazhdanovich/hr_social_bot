import asyncio
import sqlite3
import uuid
import statistics
from datetime import datetime
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove, FSInputFile
import pandas as pd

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

cursor.execute("SELECT * FROM poll_status")
if not cursor.fetchone():
    cursor.execute("INSERT INTO poll_status (is_active, start_date) VALUES (1, ?)", (datetime.now().isoformat(),))
    conn.commit()

# ================= ВОПРОСЫ =================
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

@dp.message(Command("endpoll"))
async def endpoll_cmd(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Нет доступа.")
        return
    cursor.execute("UPDATE poll_status SET is_active=0")
    conn.commit()
    await message.answer("⏹️ Опрос завершён. Сотрудники больше не могут отвечать.")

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
    
    specialist_scores = []
    manager_scores = []
    
    for row in rows:
        if row[0] == "specialist":
            specialist_scores.append((row[1], row[2], row[3]))
        else:
            manager_scores.append((row[1], row[2], row[3]))
    
    report = "📊 **РЕЗУЛЬТАТЫ ОПРОСА**\n\n"
    report += f"📅 Дата формирования: {datetime.now().strftime('%d.%m.%Y %H:%M')}\n"
    report += "━" * 30 + "\n\n"
    
    report += "👩‍💻 **СПЕЦИАЛИСТЫ**\n"
    report += "─" * 25 + "\n"
    if specialist_scores:
        total = 0
        for q_id, q_text, score in specialist_scores:
            short_text = q_text[:45] + "..." if len(q_text) > 45 else q_text
            report += f"📌 {short_text}\n"
            report += f"   ➤ Средняя оценка: **{score:.2f}** / 5\n\n"
            total += score
        avg_total = total / len(specialist_scores)
        report += f"📈 **Общий индекс специалистов:** {avg_total:.2f} / 5\n"
    else:
        report += "Нет данных\n"
    
    report += "\n" + "━" * 30 + "\n\n"
    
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
    
    await message.answer("📊 Формирую подробный отчёт... Подождите.")
    
    df_full = pd.read_sql_query("SELECT session_id, role, question_id, question_text, score FROM responses WHERE score IS NOT NULL", conn)
    
    if df_full.empty:
        await message.answer("Нет данных для отчёта.")
        return
    
    # ================= ЛИСТ 1: ВСЕ ОТВЕТЫ =================
    total_users = df_full["session_id"].nunique()
    managers = df_full[df_full["role"] == "manager"]["session_id"].nunique()
    specialists = df_full[df_full["role"] == "specialist"]["session_id"].nunique()
    
    stats_lines = pd.DataFrame([
        ["Статистика опроса", ""],
        ["Всего участников", total_users],
        ["Руководители", managers],
        ["Специалисты", specialists],
        ["", ""]
    ])
    
    df_all_answers = df_full[["session_id", "role", "question_text", "score"]].copy()
    df_all_answers.rename(columns={
        "session_id": "ID сессии",
        "role": "Роль",
        "question_text": "Вопрос",
        "score": "Оценка"
    }, inplace=True)
    
    # ================= ЛИСТ 2: СТАТИСТИКА ОПРОСА =================
    role_score_dist = df_full.groupby(["role", "score"]).size().unstack(fill_value=0)
    
    stats_rows = []
    stats_rows.append(["Показатель", "Значение"])
    stats_rows.append(["Всего участников", total_users])
    stats_rows.append(["Руководители", managers])
    stats_rows.append(["Специалисты", specialists])
    stats_rows.append(["", ""])
    stats_rows.append(["Распределение оценок:", ""])
    
    for role in ["manager", "specialist"]:
        role_name = "Руководители" if role == "manager" else "Специалисты"
        for score in range(1, 6):
            count = role_score_dist.loc[role, score] if score in role_score_dist.columns else 0
            stats_rows.append([f"{role_name} — оценка {score}", count])
    
    df_stats = pd.DataFrame(stats_rows)
    
    # ================= ЛИСТ 3: РАСШИРЕННАЯ СТАТИСТИКА =================
    all_scores = df_full["score"].tolist()
    managers_scores = df_full[df_full["role"] == "manager"]["score"].tolist()
    specialists_scores = df_full[df_full["role"] == "specialist"]["score"].tolist()
    total_employees = 477
    
    def calc_stats(scores, role_name_for_sessions, df):
        if not scores:
            return {"n": 0, "total_responses": 0, "mean": 0, "median": 0, "mode": 0, "stdev": 0,
                    "pos_pct": 0, "neg_pct": 0, "neutral_pct": 0, "share_pct": 0}
        n = len(scores)
        mean = round(statistics.mean(scores), 2)
        median = round(statistics.median(scores), 2)
        try:
            mode = statistics.mode(scores)
        except:
            mode = scores[0] if scores else 0
        stdev = round(statistics.stdev(scores), 2) if len(scores) > 1 else 0
        pos = sum(1 for s in scores if s >= 4)
        neg = sum(1 for s in scores if s <= 2)
        neutral = sum(1 for s in scores if s == 3)
        pos_pct = round((pos / n) * 100, 1) if n else 0
        neg_pct = round((neg / n) * 100, 1) if n else 0
        neutral_pct = round((neutral / n) * 100, 1) if n else 0
        sessions = df[df["role"] == role_name_for_sessions]["session_id"].nunique()
        share_pct = round((sessions / total_employees) * 100, 1) if total_employees else 0
        return {"n": sessions, "total_responses": n, "mean": mean, "median": median, "mode": mode,
                "stdev": stdev, "pos_pct": pos_pct, "neg_pct": neg_pct, "neutral_pct": neutral_pct, "share_pct": share_pct}
    
    man_stats = calc_stats(managers_scores, "manager", df_full)
    spec_stats = calc_stats(specialists_scores, "specialist", df_full)
    
    total_responses = len(all_scores)
    total_mean = round(statistics.mean(all_scores), 2) if all_scores else 0
    total_median = round(statistics.median(all_scores), 2) if all_scores else 0
    try:
        total_mode = statistics.mode(all_scores) if all_scores else 0
    except:
        total_mode = all_scores[0] if all_scores else 0
    total_stdev = round(statistics.stdev(all_scores), 2) if len(all_scores) > 1 else 0
    total_pos = sum(1 for s in all_scores if s >= 4)
    total_neg = sum(1 for s in all_scores if s <= 2)
    total_neutral = sum(1 for s in all_scores if s == 3)
    total_pos_pct = round((total_pos / total_responses) * 100, 1) if total_responses else 0
    total_neg_pct = round((total_neg / total_responses) * 100, 1) if total_responses else 0
    total_neutral_pct = round((total_neutral / total_responses) * 100, 1) if total_responses else 0
    total_share_pct = round((total_users / total_employees) * 100, 1) if total_employees else 0
    
    extended_rows = [
        ["Показатель", "Руководители", "Специалисты", "Всего"],
        ["Количество участников", man_stats["n"], spec_stats["n"], total_users],
        ["Всего ответов", man_stats["total_responses"], spec_stats["total_responses"], total_responses],
        ["Средняя оценка", man_stats["mean"], spec_stats["mean"], total_mean],
        ["Медиана", man_stats["median"], spec_stats["median"], total_median],
        ["Мода (самая частая оценка)", man_stats["mode"], spec_stats["mode"], total_mode],
        ["Стандартное отклонение", man_stats["stdev"], spec_stats["stdev"], total_stdev],
        ["Положительные оценки (4–5), %", f"{man_stats['pos_pct']}%", f"{spec_stats['pos_pct']}%", f"{total_pos_pct}%"],
        ["Отрицательные оценки (1–2), %", f"{man_stats['neg_pct']}%", f"{spec_stats['neg_pct']}%", f"{total_neg_pct}%"],
        ["Нейтральные оценки (3), %", f"{man_stats['neutral_pct']}%", f"{spec_stats['neutral_pct']}%", f"{total_neutral_pct}%"],
        ["Доля от штата (477 чел.), %", f"{man_stats['share_pct']}%", f"{spec_stats['share_pct']}%", f"{total_share_pct}%"],
    ]
    df_extended = pd.DataFrame(extended_rows[1:], columns=extended_rows[0])
    
    # ================= ЛИСТ 4: ИНДЕКСЫ =================
    index_mapping = {
        1: "ESI", 2: "ESI", 3: "TCI", 4: "WEI", 5: "ESI", 6: "ESI",
        7: "eNPS", 8: "CSEI", 9: "TCI", 10: "PDI", 11: "TCI", 12: "WEI",
        13: "PDI", 14: "PDI", 15: "PDI", 16: "TCI", 17: "WEI",
        18: "PDI", 19: "PDI", 20: "TCI", 21: "TCI", 22: "TCI",
        23: "TCI", 24: "TCI", 25: "TCI", 26: "TCI"
    }
    df_full["index_type"] = df_full["question_id"].map(index_mapping)
    
    def interpret_index(idx, val):
        if idx == "eNPS":
            if val >= 50: return "Отличный"
            if val >= 30: return "Хороший"
            if val >= 10: return "Средний"
            if val >= 0: return "Низкий"
            return "Критический"
        else:
            if val >= 4.5: return "Очень высокий"
            if val >= 4.0: return "Высокий"
            if val >= 3.0: return "Средний"
            if val >= 2.0: return "Низкий"
            return "Критический"
    
    managers_data = {}
    specialists_data = {}
    
    for role, store in [("manager", managers_data), ("specialist", specialists_data)]:
        role_df = df_full[df_full["role"] == role]
        if role_df.empty:
            continue
        store["total_avg"] = round(role_df["score"].mean(), 2)
        for idx in ["ESI", "eNPS", "WEI", "TCI", "PDI", "CSEI"]:
            idx_df = role_df[role_df["index_type"] == idx]
            if idx_df.empty:
                store[idx] = None
            elif idx == "eNPS":
                scores = idx_df["score"]
                promoters = (scores >= 9).sum()
                detractors = (scores <= 6).sum()
                total = len(scores)
                store[idx] = round(((promoters - detractors) / total) * 100, 2) if total > 0 else 0
            else:
                store[idx] = round(idx_df["score"].mean(), 2)
    
    indices_list = ["Общий индекс", "ESI", "eNPS", "WEI", "TCI", "PDI", "CSEI"]
    vertical_rows = []
    for idx in indices_list:
        row = {"Индекс": idx}
        for role_name, data in [("Руководители", managers_data), ("Специалисты", specialists_data)]:
            if idx == "Общий индекс":
                val = data.get("total_avg", "—")
                row[f"{role_name} (значение)"] = val
                row[f"{role_name} (интерпретация)"] = interpret_index("ESI", val if val != "—" else 0)
            elif idx == "eNPS":
                val = data.get(idx, "—")
                row[f"{role_name} (значение)"] = f"{val}%" if val != "—" else "—"
                row[f"{role_name} (интерпретация)"] = interpret_index("eNPS", val if val != "—" else 0)
            else:
                val = data.get(idx, "—")
                row[f"{role_name} (значение)"] = val
                row[f"{role_name} (интерпретация)"] = interpret_index(idx, val if val != "—" else 0)
        vertical_rows.append(row)
    df_indices = pd.DataFrame(vertical_rows)
    
    # ================= ЛИСТ 5: РЕКОМЕНДАЦИИ (ПОЛНЫЕ) =================
    def interpret_index_full(index_name, value):
        if index_name == "eNPS":
            if value >= 50: return "🔥 Отличный уровень лояльности (eNPS ≥ 50)"
            if value >= 30: return "👍 Хороший уровень лояльности (eNPS 30–49)"
            if value >= 10: return "😐 Средний уровень лояльности (eNPS 10–29)"
            if value >= 0: return "⚠️ Низкий уровень лояльности (eNPS 0–9)"
            return "🔴 Критический уровень лояльности (eNPS < 0)"
        else:
            if value >= 4.5: return "🔥 Очень высокий показатель (4.5–5.0)"
            if value >= 4.0: return "👍 Высокий показатель (4.0–4.49)"
            if value >= 3.0: return "😐 Средний показатель (3.0–3.99)"
            if value >= 2.0: return "⚠️ Низкий показатель (2.0–2.99)"
            return "🔴 Критический показатель (1.0–1.99)"
    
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
        return recommendations.get(index_name, {}).get(level, "Провести дополнительный анализ.")
    
    recommendations_list = []
    for role, role_name in [("manager", "Руководители"), ("specialist", "Специалисты")]:
        role_df = df_full[df_full["role"] == role]
        if role_df.empty:
            continue
        for index_type in ["ESI", "eNPS", "WEI", "TCI", "PDI", "CSEI"]:
            index_df = role_df[role_df["index_type"] == index_type]
            if not index_df.empty:
                if index_type == "eNPS":
                    scores = index_df["score"]
                    promoters = (scores >= 9).sum()
                    detractors = (scores <= 6).sum()
                    total = len(scores)
                    value = round(((promoters - detractors) / total) * 100, 2) if total > 0 else 0
                else:
                    value = round(index_df["score"].mean(), 2)
                recommendations_list.append({
                    "Роль": role_name,
                    "Индекс": index_type,
                    "Значение": value,
                    "Уровень": interpret_index_full(index_type, value),
                    "Рекомендация": get_recommendation(index_type, value, role_name)
                })
    df_recs = pd.DataFrame(recommendations_list)
    
    # ================= ФОРМИРУЕМ EXCEL =================
    excel_file = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    with pd.ExcelWriter(excel_file, engine="openpyxl") as writer:
        stats_lines.to_excel(writer, sheet_name="Все ответы", index=False, header=False, startrow=0)
        df_all_answers.to_excel(writer, sheet_name="Все ответы", index=False, startrow=len(stats_lines) + 1)
        df_stats.to_excel(writer, sheet_name="Статистика опроса", index=False, header=False)
        df_extended.to_excel(writer, sheet_name="Расширенная статистика", index=False)
        df_indices.to_excel(writer, sheet_name="Индексы (вертикально)", index=False)
        df_recs.to_excel(writer, sheet_name="Рекомендации", index=False)
    
    from aiogram.types import FSInputFile
    document = FSInputFile(excel_file)
    await message.answer_document(document, caption="📊 Полный отчёт")
    await message.answer("✅ Отчёт готов.")

@dp.message(Command("newpoll"))
async def newpoll_cmd(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Нет доступа.")
        return
    cursor.execute("DELETE FROM responses")
    cursor.execute("UPDATE poll_status SET is_active=1, start_date=?", (datetime.now().isoformat(),))
    conn.commit()
    await message.answer("✅ Новый опрос запущен. Старые данные очищены.")

async def main():
    print("🌸 Бот запущен! Полная версия")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())