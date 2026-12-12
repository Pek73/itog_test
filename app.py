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
st.caption(f"Единый тест · {len(BLOCKS)} блоков · {TOTAL} вопросов")


def init_state():
    defaults = {
        "started": False,
        "stage": "intro",  # intro, question, block_summary, final_summary
        "current_index": 0,
        "current_block": 0,
        "answers": {},       # global question index -> selected option numbers
        "checked": {},       # global question index -> bool
        "visited_blocks": [],
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def start_test():
    for key in list(st.session_state.keys()):
        if key.startswith("answer_"):
            del st.session_state[key]
    st.session_state.started = True
    st.session_state.stage = "question"
    st.session_state.current_index = 0
    st.session_state.current_block = 0
    st.session_state.answers = {}
    st.session_state.checked = {}
    st.session_state.visited_blocks = [0]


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

if st.session_state.stage == "intro":
    st.subheader("Единый тест по патологической анатомии")
    st.write("Все вопросы собраны в одном тесте и разделены на тематические блоки. После каждого блока будет показана статистика, а в конце — общий результат.")
    st.markdown("**Блоки теста:**")
    for i, block in enumerate(BLOCKS, 1):
        st.write(f"{i}. {block['name']} — {len(block['indices'])} вопросов")
    if st.button("Начать единый тест", type="primary", use_container_width=True):
        start_test()
        st.rerun()
    st.stop()

if st.session_state.stage == "final_summary":
    correct, wrong, unanswered = overall_stats()
    st.subheader("Итоговая статистика теста")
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
    st.caption("Результаты хранятся только в рамках текущего сеанса и не записываются в постоянное хранилище.")
    if st.button("Пройти тест заново", type="primary", use_container_width=True):
        start_test()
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
    st.caption("Статистика блока сохранится в общем результате этого сеанса.")
    prev_index = block["indices"][-1]
    if st.button("Вернуться к последнему вопросу блока", use_container_width=True):
        st.session_state.current_index = prev_index
        st.session_state.stage = "question"
        st.rerun()
    if bi + 1 < len(BLOCKS):
        if st.button("Перейти к следующему блоку →", type="primary", use_container_width=True):
            st.session_state.current_block = bi + 1
            st.session_state.current_index = BLOCKS[bi + 1]["indices"][0]
            st.session_state.visited_blocks.append(bi + 1)
            st.session_state.stage = "question"
            st.rerun()
    else:
        if st.button("Показать общий результат теста", type="primary", use_container_width=True):
            st.session_state.stage = "final_summary"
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

if bi not in st.session_state.visited_blocks:
    st.session_state.visited_blocks.append(bi)

st.progress((idx + 1) / TOTAL)
st.markdown(f"<div class='question-number'>Блок {bi + 1} из {len(BLOCKS)} · Вопрос {idx + 1} из {TOTAL}</div>", unsafe_allow_html=True)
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
        "Варианты ответа",
        options=numbers,
        format_func=lambda n: option_labels[n],
        key=answer_key,
        index=None,
        disabled=already_checked,
        label_visibility="collapsed",
    )
    selected_numbers = [selected] if selected is not None else []

if not already_checked:
    if st.button("Проверить ответ", type="primary", use_container_width=True):
        if not selected_numbers:
            st.warning("Сначала выберите вариант ответа.")
        else:
            chosen = sorted(map(int, selected_numbers))
            st.session_state.answers[idx] = chosen
            st.session_state.checked[idx] = set(chosen) == correct_numbers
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
with prev_col:
    if st.button("← Предыдущий вопрос", disabled=(idx == 0), use_container_width=True):
        st.session_state.current_index = idx - 1
        st.session_state.current_block = index_to_block[idx - 1]
        st.rerun()
with next_col:
    is_last_in_block = idx == block["indices"][-1]
    if is_last_in_block:
        button_label = "Завершить блок и увидеть статистику →"
    else:
        button_label = "Следующий вопрос →"
    if st.button(button_label, disabled=(idx == TOTAL - 1 and not is_last_in_block), type="primary", use_container_width=True):
        if is_last_in_block:
            st.session_state.stage = "block_summary"
        else:
            st.session_state.current_index = idx + 1
            st.session_state.current_block = index_to_block[idx + 1]
        st.rerun()

answered_total = len(st.session_state.checked)
correct_total = sum(1 for v in st.session_state.checked.values() if v)
st.caption(f"Проверено: {answered_total} из {TOTAL} · Правильных на данный момент: {correct_total}")
