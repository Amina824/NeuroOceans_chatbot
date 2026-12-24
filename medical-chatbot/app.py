import uuid
from pathlib import Path

import streamlit as st

import agent
import config
import retriever
from ingest import SUPPORTED, build_index
from memory import ChatMemory
from safety import is_urgent, urgent_message

st.set_page_config(page_title="Medical Guidance Assistant", page_icon="🩺", layout="wide")


@st.cache_resource
def get_memory():
    return ChatMemory()


def show_steps(steps):
    if not steps:
        return
    with st.expander(f"Tool calls ({len(steps)})"):
        for number, step in enumerate(steps, 1):
            st.markdown(f"**{number}. {step['tool']}**")
            st.json(step["args"])
            result = step["result"]
            if step["tool"] == "search_health_knowledge" and isinstance(result, list):
                for hit in result:
                    st.caption(f"{hit['source']} · page {hit['page']} · score {hit['score']}")
                    st.text(hit["text"])
            elif step["tool"] == "search_pubmed" and isinstance(result, list):
                for paper in result:
                    st.markdown(f"[{paper['title']}]({paper['url']})")
                    st.caption(f"{paper['journal']} · {paper['year']} · PMID {paper['pmid']}")
            else:
                st.json(result)


memory = get_memory()

if "sid" not in st.query_params:
    st.query_params["sid"] = uuid.uuid4().hex
session_id = st.query_params["sid"]

with st.sidebar:
    st.header("Knowledge base")

    uploads = st.file_uploader(
        "Add health documents",
        type=[s.lstrip(".") for s in SUPPORTED],
        accept_multiple_files=True,
    )

    if st.button("Build / update index", width="stretch"):
        try:
            config.DOCS_DIR.mkdir(exist_ok=True)
            for file in uploads or []:
                (config.DOCS_DIR / Path(file.name).name).write_bytes(file.getvalue())

            with st.spinner("Indexing..."):
                report = build_index()

            st.success(
                f"Added {len(report['added'])}, updated {len(report['updated'])}, "
                f"removed {len(report['removed'])}, unchanged {len(report['skipped'])}"
            )
            for failure in report["failed"]:
                st.error(failure)
        except Exception as error:
            st.error(f"Indexing failed: {error}")

    stats = retriever.index_stats()
    st.metric("Chunks indexed", sum(stats.values()))
    if stats:
        st.bar_chart(stats, horizontal=True)

    st.header("Chat history")
    if memory.persistent:
        st.success("Saved in Redis")
    else:
        st.warning("Redis is not running. History will be lost when the app stops.")

    if st.button("Delete this chat", width="stretch"):
        memory.clear(session_id)
        st.rerun()

    if st.button("New chat", width="stretch"):
        st.query_params["sid"] = uuid.uuid4().hex
        st.rerun()

st.title("🩺 Medical Guidance Assistant")
st.info(
    "General health information only. This is not a diagnosis. "
    f"In an emergency call {config.EMERGENCY_NUMBER}."
)

history = memory.get(session_id)

for message in history:
    with st.chat_message(message["role"]):
        if message.get("urgent"):
            st.error(urgent_message())
        st.markdown(message["content"])
        show_steps(message.get("steps"))

question = st.chat_input("Describe your question")

if question:
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        urgent = is_urgent(question)
        if urgent:
            st.error(urgent_message())
        try:
            user_message = {"role": "user", "content": question}
            with st.spinner("Looking into it..."):
                answer, steps = agent.ask(history + [user_message])
            st.markdown(answer)
            show_steps(steps)
            memory.add(session_id, user_message)
            memory.add(
                session_id,
                {"role": "assistant", "content": answer, "steps": steps, "urgent": urgent},
            )
        except Exception as error:
            st.error(f"Something went wrong: {error}")
