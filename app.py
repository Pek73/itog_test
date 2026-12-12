import json
from pathlib import Path
from collections import defaultdict
import streamlit as st

st.set_page_config(
    page_title="Тест по патологической анатомии",
    page_icon="🧠",
    layout="centered",
)

BASE_DIR = Path(__file__).parent
QUESTIONS_PATH = BASE_DIR / "questions.json"
BANNER_PATH = BASE_DIR / "banner.png"

st.markdown("""
<style>
.block-container {max-width: 860px; padding-top: 1.5rem; padding-bottom: 3rem;}
.question-number {color: #89949a; font-size: .92rem; margin-bottom: .45rem;}
div.stButton > button {border-radius: 10px; min-height: 2.65rem;}
div[data-testid="stCheckbox"] {padding: .2rem 0;}
</style>
""", unsafe_allow_html=True)

@st.cache_data(show_spinner=False)
def load_questions():
    with QUESTIONS_PATH.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list) or not data:
        raise ValueError("questions.json пустой или имеет неверный формат.")
    for i, q in enumerate(data, 1):
        required = {"num", "q", "opts", "correct", "section"}
        if not required.issubset(q):
            raise ValueError(f"Вопрос {i}: отсутствуют обязательные поля.")
        option_numbers = {int(o["number"]) for o in q["opts"]}
        if not q["correct"] or not set(map(int, q["correct"])).issubset(option_numbers):
            raise ValueError(f"Вопрос {i}: проверьте правильные ответы в questions.json.")
    return data

try:
    QUESTIONS = load_questions()
except Exception as exc:
    st.error(f"Не удалось загрузить тест: {exc}")
    st.info("Проверьте, что questions.json находится в том же GitHub-репозитории, что и app.py.")
    st.stop()

# Preserve the order of sections and questions as they appear in the source file.
BLOCKS = []
for q in QUESTIONS:
    section = q["section"]
    if not BLOCKS or BLOCKS[-1]["name"] != section:
        BLOCKS.append({"name": section, "indices": []})
    BLOCKS[-1]["indices"].append(len(sum((b["indices"] for b in BLOCKS[:-1]), [])) + len(BLOCKS[-1]["indices"]))

# A direct index-to-block lookup makes navigation independent of local question numbering.
index_to_block = {}
for block_index, block in enumerate(BLOCKS):
    for question_index in block["indices"]:
        index_to_block[question_index] = block_index

TOTAL = len(QUESTIONS)

if BANNER_PATH.exists():
    st.image(str(BANNER_PATH), use_container_width=True)
else:
    st.title("Тест по патологической анатомии")
st.caption(f"14 тематических блоков · {TOTAL} вопросов")


def init_state():
    defaults = {
        "stage": "menu",             # menu, question, block_summary, final_summary
        "mode": None,                 # "all" or "single"
        "current_index": 0,
        "current_block": 0,
        "answers": {},               # global question index -> chosen option numbers
        "checked": {},               # global question index -> bool
        "completed_blocks": [],
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def reset_session():
    for key in list(st.session_state.keys()):
        if key.startswith("answer_"):
            del st.session_state[key]
    st.session_state.mode = None
    st.session_state.stage = "menu"
    st.session_state.current_index = 0
    st.session_state.current_block = 0
    st.session_state.answers = {}
    st.session_state.checked = {}
    st.session_state.completed_blocks = []


def start_all():
    reset_session()
    st.session_state.mode = "all"
    st.session_state.stage = "question"
    st.session_state.current_index = 0
    st.session_state.current_block = 0


def start_single_block(block_index):
    # Keep answers from other blocks in this same browser session.
    st.session_state.mode = "single"
    st.session_state.current_block = block_index
    st.session_state.current_index = BLOCKS[block_index]["indices"][0]
    st.session_state.stage = "question"


def block_stats(block_index):
    indices = BLOCKS[block_index]["indices"]
    checked_indices = [i for i in indices if i in st.session_state.checked]
    correct = sum(1 for i in checked_indices if st.session_state.checked[i])
    wrong = len(checked_indices) - correct
    unanswered = len(indices) - len(checked_indices)
    return len(indices), correct, wrong, unanswered


def overall_stats():
    checked_indices = list(st.session_state.checked.keys())
    correct = sum(1 for i in checked_indices if st.session_state.checked[i])
    wrong = len(checked_indices) - correct
    unanswered = TOTAL - len(checked_indices)
    return correct, wrong, unanswered


init_state()

# Main menu: independent block mode or one continuous test.
if st.session_state.stage == "menu":
    st.subheader("Выберите режим прохождения")
    st.write("Можно пройти любой тематический блок отдельно или запустить единый тест со всеми вопросами.")
    if st.button("Пройти общий тест — все блоки", type="primary", use_container_width=True):
        start_all()
        st.rerun()
    st.markdown("### Отдельные блоки")
    for bi, block in enumerate(BLOCKS):
        count, correct, wrong, unanswered = block_stats(bi)
        already_done = bi in st.session_state.completed_blocks
        col1, col2 = st.columns([4, 1])
        with col1:
            status = f" · Результат в этом сеансе: {correct}/{count}" if already_done else ""
            st.write(f"**{bi + 1}. {block['name']}**  \n{count} вопросов{status}")
        with col2:
            if st.button("Открыть", key=f"open_block_{bi}", use_container_width=True):
                start_single_block(bi)
                st.rerun()
    if st.session_state.checked:
        st.divider()
        correct, wrong, unanswered = overall_stats()
        st.markdown("### Общая статистика текущего сеанса")
        a, b, c = st.columns(3)
        a.metric("Правильных", correct)
        b.metric("Неправильных", wrong)
        c.metric("Без ответа", unanswered)
        if st.button("Сбросить результаты и начать новый сеанс", use_container_width=True):
            reset_session()
            st.rerun()
    st.stop()

if st.session_state.stage == "final_summary":
    correct, wrong, unanswered = overall_stats()
    st.subheader("Итоговая статистика общего теста")
    c1, c2, c3 = st.columns(3)
    c1.metric("Правильных", correct)
    c2.metric("Неправильных", wrong)
    c3.metric("Без ответа", unanswered)
    st.progress(correct / TOTAL if TOTAL else 0)
    st.write(f"**Итог: {correct} из {TOTAL} ({correct / TOTAL * 100:.1f}%).**")
    st.divider()
    st.markdown("### Результаты по блокам")
    for bi, block in enumerate(BLOCKS):
        count, b_correct, b_wrong, b_unanswered = block_stats(bi)
        with st.expander(f"{bi + 1}. {block['name']} — {b_correct}/{count} правильно", expanded=False):
            a, b, c = st.columns(3)
            a.metric("Правильных", b_correct)
            b.metric("Неправильных", b_wrong)
            c.metric("Без ответа", b_unanswered)
    if st.button("Вернуться к выбору блоков", use_container_width=True):
        st.session_state.stage = "menu"
        st.session_state.mode = None
        st.rerun()
    if st.button("Начать новый сеанс с очисткой результатов", type="primary", use_container_width=True):
        reset_session()
        st.rerun()
    st.stop()

if st.session_state.stage == "block_summary":
    bi = st.session_state.current_block
    block = BLOCKS[bi]
    count, correct, wrong, unanswered = block_stats(bi)
    st.subheader(f"Результат блока {bi + 1}")
    st.markdown(f"### {block['name']}")
    a, b, c = st.columns(3)
    a.metric("Правильных", correct)
    b.metric("Неправильных", wrong)
    c.metric("Без ответа", unanswered)
    st.progress(correct / count if count else 0)
    st.write(f"Результат блока: **{correct} из {count}** ({correct / count * 100:.1f}%).")
    if bi not in st.session_state.completed_blocks:
        st.session_state.completed_blocks.append(bi)
    st.caption("Результат сохранён в статистике текущего сеанса.")
    last_index = block["indices"][-1]
    if st.button("Вернуться к последнему вопросу блока", use_container_width=True):
        st.session_state.current_index = last_index
        st.session_state.stage = "question"
        st.rerun()
    if st.session_state.mode == "all":
        if bi + 1 < len(BLOCKS):
            if st.button("Перейти к следующему блоку →", type="primary", use_container_width=True):
                st.session_state.current_block = bi + 1
                st.session_state.current_index = BLOCKS[bi + 1]["indices"][0]
                st.session_state.stage = "question"
                st.rerun()
        else:
            if st.button("Показать общую статистику", type="primary", use_container_width=True):
                st.session_state.stage = "final_summary"
                st.rerun()
    else:
        if st.button("Вернуться к выбору блоков", type="primary", use_container_width=True):
            st.session_state.stage = "menu"
            st.session_state.mode = None
            st.rerun()
    st.stop()

# Question view
idx = int(st.session_state.current_index)
idx = max(0, min(idx, TOTAL - 1))
st.session_state.current_index = idx
bi = index_to_block[idx]
st.session_state.current_block = bi
block = BLOCKS[bi]
q = QUESTIONS[idx]
block_position = block["indices"].index(idx)

if st.session_state.mode == "single":
    progress_value = (block_position + 1) / len(block["indices"])
    progress_label = f"Блок {bi + 1} из {len(BLOCKS)} · Вопрос {block_position + 1} из {len(block['indices'])}"
else:
    progress_value = (idx + 1) / TOTAL
    progress_label = f"Общий тест · Блок {bi + 1} из {len(BLOCKS)} · Вопрос {idx + 1} из {TOTAL}"

st.progress(progress_value)
st.markdown(f"<div class='question-number'>{progress_label}</div>", unsafe_allow_html=True)
st.caption(block["name"])
st.markdown(f"### {q['q']}")
correct_numbers = set(map(int, q["correct"]))
option_labels = {int(o["number"]): f"{o['number']}) {o['text']}" for o in q["opts"]}

if len(correct_numbers) > 1:
    st.caption("Выберите все правильные варианты ответа.")
else:
    st.caption("Выберите один правильный вариант ответа.")

already_checked = idx in st.session_state.checked
answer_key = f"answer_{idx}"
if len(correct_numbers) > 1:
    selected_numbers = []
    saved = set(st.session_state.answers.get(idx, []))
    for number, label in option_labels.items():
        key = f"{answer_key}_{number}"
        if key not in st.session_state:
            st.session_state[key] = number in saved
        if st.checkbox(label, key=key, disabled=already_checked):
            selected_numbers.append(number)
else:
    numbers = list(option_labels.keys())
    saved = st.session_state.answers.get(idx, [])
    default_value = saved[0] if saved else None
    if answer_key not in st.session_state:
        st.session_state[answer_key] = default_value
    selected = st.radio(
        "Варианты ответа", options=numbers,
        format_func=lambda n: option_labels[n], key=answer_key,
        index=None, disabled=already_checked, label_visibility="collapsed",
    )
    selected_numbers = [selected] if selected is not None else []

if not already_checked:
    if st.button("Проверить ответ", type="primary", use_container_width=True):
        if not selected_numbers:
            st.warning("Сначала выберите вариант ответа.")
        else:
            st.session_state.answers[idx] = sorted(map(int, selected_numbers))
            st.session_state.checked[idx] = set(map(int, selected_numbers)) == correct_numbers
            st.rerun()
else:
    if st.session_state.checked[idx]:
        st.success("Правильно!")
    else:
        st.error("Неправильно. Правильный ответ:")
    for number in sorted(correct_numbers):
        st.write(option_labels[number])

st.divider()
prev_col, next_col = st.columns(2)
block_indices = block["indices"]
with prev_col:
    previous_exists = block_position > 0 if st.session_state.mode == "single" else idx > 0
    if st.button("← Предыдущий вопрос", disabled=not previous_exists, use_container_width=True):
        st.session_state.current_index = idx - 1
        st.rerun()
with next_col:
    is_last_in_block = idx == block_indices[-1]
    if st.session_state.mode == "single":
        next_disabled = block_position == len(block_indices) - 1 and not is_last_in_block
        next_label = "Завершить блок и увидеть статистику →" if is_last_in_block else "Следующий вопрос →"
    else:
        next_disabled = idx == TOTAL - 1 and not is_last_in_block
        next_label = "Завершить блок и увидеть статистику →" if is_last_in_block else "Следующий вопрос →"
    if st.button(next_label, disabled=next_disabled, type="primary", use_container_width=True):
        if is_last_in_block:
            st.session_state.stage = "block_summary"
        else:
            st.session_state.current_index = idx + 1
        st.rerun()

answered_total = len(st.session_state.checked)
correct_total = sum(1 for value in st.session_state.checked.values() if value)
st.caption(f"Проверено в этом сеансе: {answered_total} из {TOTAL} · Правильных: {correct_total}")
if st.button("Выйти к выбору блоков", use_container_width=True):
    st.session_state.stage = "menu"
    st.session_state.mode = None
    st.rerun()
