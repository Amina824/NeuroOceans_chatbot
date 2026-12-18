import io, math, os, re, sqlite3
from collections import Counter

import streamlit as st
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(override=True)  # reads OPENAI_API_KEY and OPENAI_MODEL from .env

MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
st.set_page_config(page_title="Document Chatbot", page_icon="📄", layout="wide")


# ---------- storage ----------
def db():
    c = sqlite3.connect("docs.db")
    c.row_factory = sqlite3.Row
    return c


with db() as c:
    c.execute(
        """CREATE TABLE IF NOT EXISTS documents(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, content TEXT,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP)"""
    )


def extract_text(f) -> str:
    data = f.getvalue()
    if f.name.lower().endswith(".pdf"):
        from pypdf import PdfReader
        return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
    return data.decode("utf-8", errors="ignore")


def add_doc(f):
    with db() as c:
        c.execute("INSERT INTO documents(name, content) VALUES (?,?)", (f.name, extract_text(f)))


def update_doc(doc_id, f):
    with db() as c:
        c.execute(
            "UPDATE documents SET name=?, content=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (f.name, extract_text(f), doc_id),
        )


def delete_doc(doc_id):
    with db() as c:
        c.execute("DELETE FROM documents WHERE id=?", (doc_id,))


def list_docs():
    with db() as c:
        return c.execute(
            "SELECT id, name, length(content) AS chars, updated_at FROM documents ORDER BY id DESC"
        ).fetchall()


# ---------- retrieval ----------
def tokens(s):
    return re.findall(r"\w+", s.lower())


def chunks(text, size=200, overlap=40):
    words = text.split()
    for i in range(0, max(len(words), 1), size - overlap):
        yield " ".join(words[i : i + size])


def retrieve(question, k=5):
    q = set(tokens(question))
    with db() as c:
        docs = c.execute("SELECT name, content FROM documents").fetchall()
    pool = [(d["name"], ch) for d in docs for ch in chunks(d["content"]) if ch.strip()]
    if not pool:
        return []
    df = Counter(t for _, ch in pool for t in set(tokens(ch)))
    n = len(pool)

    def score(ch):
        tf = Counter(tokens(ch))
        return sum(tf[t] * math.log(1 + n / df[t]) for t in q if t in tf)

    ranked = sorted(pool, key=lambda p: score(p[1]), reverse=True)[:k]
    return [r for r in ranked if score(r[1]) > 0]


def ask_llm(question, history, api_key):
    hits = retrieve(question)
    context = "\n\n".join(f"[{n}]\n{t}" for n, t in hits) or "(no matching documents)"
    system = (
        "You are a helpful assistant. Answer using ONLY the document excerpts below. "
        "If the answer is not in them, say you couldn't find it in the uploaded documents. "
        "Mention the document name when useful.\n\n<documents>\n" + context + "\n</documents>"
    )
    msgs = [{"role": "system", "content": system}]
    msgs += [{"role": m["role"], "content": m["content"]} for m in history[-10:]]
    msgs.append({"role": "user", "content": question})
    client = OpenAI(api_key=api_key)
    resp = client.chat.completions.create(model=MODEL, messages=msgs)
    return resp.choices[0].message.content, sorted({n for n, _ in hits})


# ---------- sidebar: document management ----------
with st.sidebar:
    api_key = st.text_input("OpenAI API key", type="password",
                            value=os.getenv("OPENAI_API_KEY", ""),
                            help="Get one at platform.openai.com/api-keys")
    api_key = api_key.strip().strip('"').strip("'")
    if api_key:
        st.caption(f"Using key ending in …{api_key[-4:]}")
    st.divider()
    st.header("📁 Documents")

    new = st.file_uploader("Upload documents", type=["txt", "md", "pdf"],
                           accept_multiple_files=True, key=f"up{st.session_state.get('up_n', 0)}")
    if new:
        for f in new:
            add_doc(f)
        st.session_state["up_n"] = st.session_state.get("up_n", 0) + 1  # reset uploader
        st.rerun()

    docs = list_docs()
    st.caption(f"{len(docs)} document(s)")
    for d in docs:
        with st.expander(f"📄 {d['name']}"):
            st.caption(f"{d['chars']} characters · updated {d['updated_at']}")
            rep = st.file_uploader("Replace with new file", type=["txt", "md", "pdf"],
                                   key=f"rep{d['id']}")
            if rep and st.button("Update", key=f"upd{d['id']}"):
                update_doc(d["id"], rep)
                st.rerun()
            if st.button("🗑 Delete", key=f"del{d['id']}"):
                delete_doc(d["id"])
                st.rerun()

# ---------- main: chat ----------
st.title("📄 Chat with your documents")

if "messages" not in st.session_state:
    st.session_state.messages = []

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m.get("sources"):
            st.caption("Sources: " + ", ".join(m["sources"]))

if q := st.chat_input("Ask about your documents..."):
    st.session_state.messages.append({"role": "user", "content": q})
    with st.chat_message("user"):
        st.markdown(q)
    with st.chat_message("assistant"):
        if not api_key:
            st.error("Enter your OpenAI API key in the sidebar first.")
            st.stop()
        with st.spinner("Searching documents..."):
            try:
                answer, sources = ask_llm(q, st.session_state.messages[:-1], api_key)
            except Exception as e:
                st.error(f"OpenAI error: {e}")
                st.stop()
        st.markdown(answer)
        if sources:
            st.caption("Sources: " + ", ".join(sources))
    st.session_state.messages.append({"role": "assistant", "content": answer, "sources": sources})