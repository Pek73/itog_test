import json
from pathlib import Path
import streamlit as st

st.set_page_config(
    page_title="Тест по патологической анатомии",
    page_icon="🌹",
    layout="centered",
)

BASE_DIR = Path(__file__).parent
QUESTIONS_FILE = BASE_DIR / "questions.json"
BANNER_FILE = BASE_DIR / "banner.png"

st.markdown("""
<style>
.block-container {max-width: 900px; padding-top: 1.6rem; padding-bottom: 3rem;}
.question-card {padding: 1.15rem 1.25rem; border: 1px solid rgba(120,140,150,.25); border-radius: 14px; margin: .6rem 0 1rem;}
.small-muted {color: #75838a; font-size: .9rem;}
div.stButton > button {border-radius: 10px; min-height: 2.65rem;}
</style>
""", unsafe_allow_html=True)

@st.cache_data(show_spinner=False)
def load_questions():
    with QUESTIONS_FILE.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list) or not data:
        raise ValueError("questions.json пустой или имеет неверный формат")
    for i, q in enumerate(data, 1):
        required = {"num", "q", "opts", "correct", "section"}
        if not required.issubset(q):
            raise ValueError(f"В вопросе {i} отсутствуют обязательные поля")
        if not q["opts"] or not q["correct"]:
            raise ValueError(f"В вопросе {i} отсутствуют варианты или ключ ответа")
        available = {int(o["number"]) for o in q["opts"]}
        if not set(map(int, q["correct"])).issubset(available):
            raise ValueError(f"В вопросе {i} ключ ответа не совпадает с вариантами")
    return data

try:
    QUESTIONS = load_questions()
except Exception as exc:
    st.error(f"Не удалось загрузить тест: {exc}")
    st.info("Проверьте, что questions.json загружен в тот же GitHub-репозиторий, что и app.py.")
    st.stop()

TOTAL = len(QUESTIONS)

if BANNER_FILE.exists():
    st.image(str(BANNER_FILE), use_container_width=True)
else:
    st.title("Тест по патологической анатомии")

st.caption(f"Общая и частная патологическая анатомия · {TOTAL} вопросов")

# All progress is kept only in the current Streamlit session.
def init_state():
    defaults = {
        "test_started": False,
        "test_finished": False,
        "current_index": 0,
        "start_index": 0,
        "saved_answers": {},       # question index -> list of selected option numbers
        "checked_answers": {},     # question index -> bool
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def start_test(start_number: int):
    # Reset only this run; nothing is written to a database or file.
    for key in list(st.session_state.keys()):
        if key.startswith("selection_"):
            del st.session_state[key]
    st.session_state.test_started = True
    st.session_state.test_finished = False
    st.session_state.start_index = start_number - 1
    st.session_state.current_index = start_number - 1
    st.session_state.saved_answers = {}
    st.session_state.checked_answers = {}


init_state()

if not st.session_state.test_started:
    st.subheader("Начало тестирования")
    st.write("Выберите номер вопроса, с которого хотите начать. В тесте доступны все вопросы, к ним можно возвращаться в любом порядке.")
    start_number = st.number_input(
        "Начать с вопроса №", min_value=1, max_value=TOTAL, value=1, step=1
    )
    if st.button("Начать тест", type="primary", use_container_width=True):
        start_test(int(start_number))
        st.rerun()
    st.stop()

if st.session_state.test_finished:
    checked = st.session_state.checked_answers
    correct_count = sum(1 for value in checked.values() if value)
    answered_count = len(checked)
    wrong_count = answered_count - correct_count
    unanswered_count = TOTAL - answered_count
    st.subheader("Результаты прохождения")
    col1, col2, col3 = st.columns(3)
    col1.metric("Правильно", correct_count)
    col2.metric("Неправильно", wrong_count)
    col3.metric("Без ответа", unanswered_count)
    st.progress(correct_count / TOTAL if TOTAL else 0)
    st.write(f"Результат: **{correct_count} из {TOTAL}** вопросов.")
    st.caption("В зачёт неправильных входят только проверенные ответы. Пропущенные вопросы показаны отдельно.")
    if st.button("Пройти тест заново", type="primary", use_container_width=True):
        start_test(1)
        st.rerun()
    st.stop()

idx = int(st.session_state.current_index)
idx = max(0, min(idx, TOTAL - 1))
st.session_state.current_index = idx
question = QUESTIONS[idx]

st.progress((idx + 1) / TOTAL)
head_col, status_col = st.columns([3, 1])
with head_col:
    st.markdown(f"**Вопрос {idx + 1} из {TOTAL}**")
with status_col:
    if idx in st.session_state.checked_answers:
        st.caption("Проверен ✓")
    elif idx in st.session_state.saved_answers:
        st.caption("Ответ сохранён")
    else:
        st.caption("Не отвечен")

st.caption(question["section"])
st.markdown(f"### {question['q']}")
option_labels = {
    int(opt["number"]): f'{opt["number"]}) {opt["text"]}'
    for opt in question["opts"]
}
correct_numbers = set(map(int, question["correct"]))
if len(correct_numbers) > 1:
    st.caption("Выберите все правильные варианты ответа.")
else:
    st.caption("Выберите один правильный вариант ответа.")

# Показываем все варианты прямо на странице: radio для одного ответа,
# отдельные checkbox для вопросов с несколькими правильными ответами.
selected_numbers = []
if len(correct_numbers) > 1:
    st.caption("Отметьте все подходящие варианты:")
    for number, label in option_labels.items():
        checkbox_key = f"selection_{idx}_{number}"
        if checkbox_key not in st.session_state:
            st.session_state[checkbox_key] = number in st.session_state.saved_answers.get(idx, [])
        if st.checkbox(label, key=checkbox_key):
            selected_numbers.append(number)
else:
    st.caption("Выберите один вариант:")
    radio_key = f"selection_{idx}"
    saved = st.session_state.saved_answers.get(idx, [])
    default_choice = saved[0] if saved else None
    if radio_key not in st.session_state:
        st.session_state[radio_key] = default_choice
    selected = st.radio(
        "Варианты ответа",
        options=list(option_labels.keys()),
        format_func=lambda n: option_labels[n],
        key=radio_key,
        label_visibility="collapsed",
    )
    if selected is not None:
        selected_numbers = [int(selected)]

if st.button("Проверить ответ", type="primary", use_container_width=True):
    if not selected_numbers:
        st.warning("Сначала выберите хотя бы один вариант ответа.")
    else:
        chosen = sorted(map(int, selected_numbers))
        st.session_state.saved_answers[idx] = chosen
        st.session_state.checked_answers[idx] = set(chosen) == correct_numbers
        st.rerun()

if idx in st.session_state.checked_answers:
    if st.session_state.checked_answers[idx]:
        st.success("Правильно!")
    else:
        st.error("Неправильно. Правильный ответ показан ниже.")
    correct_labels = [option_labels[n] for n in sorted(correct_numbers)]
    st.markdown("**Правильный ответ:**")
    for label in correct_labels:
        st.write(label)

st.divider()
nav_left, nav_mid, nav_right = st.columns([1, 1.4, 1])
with nav_left:
    if st.button("← Назад", disabled=(idx == 0), use_container_width=True):
        st.session_state.current_index = idx - 1
        st.rerun()
with nav_mid:
    jump_number = st.number_input(
        "Перейти к вопросу", min_value=1, max_value=TOTAL,
        value=idx + 1, step=1, key="jump_number"
    )
    if st.button("Перейти", use_container_width=True):
        st.session_state.current_index = int(jump_number) - 1
        st.rerun()
with nav_right:
    if st.button("Далее →", disabled=(idx == TOTAL - 1), use_container_width=True):
        st.session_state.current_index = idx + 1
        st.rerun()

answered = len(st.session_state.checked_answers)
st.caption(f"Проверено: {answered} из {TOTAL}. Ответы сохраняются только в текущем прохождении.")
if st.button("Завершить тест и посмотреть результат", use_container_width=True):
    st.session_state.test_finished = True
    st.rerun()
