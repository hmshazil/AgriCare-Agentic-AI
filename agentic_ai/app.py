import os
import re
import hmac
import hashlib
import sqlite3
import uuid
import streamlit as st
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage
from agent import agricare_graph

st.set_page_config(page_title="AgriCare Agentic AI", page_icon="🌱", layout="wide")


def clean_markdown(text: str) -> str:
    # Replace raw HTML <br> tags (and optional bullet dot after them) inside Markdown tables with clean separators
    return re.sub(r"<br\s*/?>\s*[•\-\*]?\s*", " | ", text, flags=re.IGNORECASE)


# ---------------------------------------------------------
# 1. Security Gate: Verify Signed Parameters from PHP App
# ---------------------------------------------------------
HMAC_SECRET = b"agricare_hmac_secret_2026"
params = st.query_params
uid = str(params.get("uid", "")).strip()
role = str(params.get("role", "")).strip().lower()
sig = str(params.get("sig", "")).strip()

expected_sig = hmac.new(HMAC_SECRET, f"{uid}:{role}".encode("utf-8"), hashlib.sha256).hexdigest()

if not uid or not uid.isdigit() or not hmac.compare_digest(sig, expected_sig):
    st.error("🔒 **Unauthorized Access:** Please log in to your AgriCare portal first and click **AI Assistant** from the navigation menu.")
    st.stop()

current_user_id = int(uid)
user_prefix = f"user_{current_user_id}__"


# ---------------------------------------------------------
# 2. Thread Lookup: Admin Sees All Users; Farmer Sees Own Only
# ---------------------------------------------------------
def get_accessible_threads(user_role: str, prefix: str) -> list[str]:
    db_path = os.path.join(os.path.dirname(__file__), "agricare_memory.sqlite")
    if not os.path.exists(db_path):
        return []
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        if user_role == "admin":
            cursor.execute(
                "SELECT DISTINCT thread_id FROM checkpoints WHERE thread_id LIKE 'user_%' ORDER BY rowid DESC"
            )
        else:
            cursor.execute(
                "SELECT DISTINCT thread_id FROM checkpoints WHERE thread_id LIKE ? ORDER BY rowid DESC",
                (f"{prefix}%",),
            )
        rows = [row[0] for row in cursor.fetchall()]
        conn.close()
        return rows
    except Exception:
        return []


def format_thread_label(tid: str) -> str:
    # Format: user_<id>__<chat_hex>
    if tid.startswith("user_") and "__" in tid:
        user_part, chat_hex = tid.split("__", 1)
        owner_id = user_part.replace("user_", "")
        if role == "admin":
            tag = "You (Admin)" if owner_id == str(current_user_id) else f"Farmer #{owner_id}"
            return f"{tag} — Chat #{chat_hex}"
        return f"Chat #{chat_hex}"
    return tid


st.title("🌱 AgriCare — Agentic Crop Health & Advisory System")

with st.sidebar:
    st.header("Session & Farmer Context")
    if role == "admin":
        st.info(f"🛡️ **Admin Mode** (User #{current_user_id}) — Viewing all user conversations")
    else:
        st.success(f"Authenticated Farmer ID: **#{current_user_id}**")

    saved_threads = get_accessible_threads(role, user_prefix)

    # Farmer apni hi thread par default ho; Admin sab ki thread select kar sakta hai
    if "thread_id" not in st.session_state:
        st.session_state.thread_id = saved_threads[0] if saved_threads else f"{user_prefix}{uuid.uuid4().hex[:8]}"
    elif role != "admin" and not st.session_state.thread_id.startswith(user_prefix):
        st.session_state.thread_id = saved_threads[0] if saved_threads else f"{user_prefix}{uuid.uuid4().hex[:8]}"

    if st.session_state.thread_id not in saved_threads:
        saved_threads.insert(0, st.session_state.thread_id)

    selected_thread = st.selectbox(
        "All Farmer Conversations" if role == "admin" else "Your Saved Conversations",
        options=saved_threads,
        index=saved_threads.index(st.session_state.thread_id),
        format_func=format_thread_label,
    )
    st.session_state.thread_id = selected_thread

    if st.button("➕ Start New Chat", use_container_width=True):
        st.session_state.thread_id = f"{user_prefix}{uuid.uuid4().hex[:8]}"
        st.rerun()

    st.divider()
    MAX_IMAGES = 5
    uploaded_leaves = st.file_uploader(
        f"Upload Leaf Image(s) (Max {MAX_IMAGES} at a time)",
        type=["jpg", "jpeg", "png", "webp"],
        accept_multiple_files=True
    )

    saved_img_paths = []
    if uploaded_leaves:
        if len(uploaded_leaves) > MAX_IMAGES:
            st.warning(f"⚠️ Maximum {MAX_IMAGES} images allowed at once. Only the first {MAX_IMAGES} images will be analyzed.")
            uploaded_leaves = uploaded_leaves[:MAX_IMAGES]

        os.makedirs("temp_uploads", exist_ok=True)
        for idx, leaf_file in enumerate(uploaded_leaves, start=1):
            safe_filename = f"u{current_user_id}_{uuid.uuid4().hex[:6]}_{leaf_file.name}"
            full_path = os.path.abspath(os.path.join("temp_uploads", safe_filename))
            with open(full_path, "wb") as f:
                f.write(leaf_file.getbuffer())
            saved_img_paths.append(full_path)
            st.image(full_path, caption=f"Leaf #{idx}: {leaf_file.name}", use_container_width=True)

config = {"configurable": {"thread_id": st.session_state.thread_id}}
current_state = agricare_graph.get_state(config)
history_messages = current_state.values.get("messages", []) if current_state.values else []

for msg in history_messages:
    if isinstance(msg, HumanMessage):
        display_text = msg.content.split("]\n", 1)[-1] if msg.content.startswith("[Context:") else msg.content
        with st.chat_message("user"):
            st.markdown(display_text)
    elif isinstance(msg, AIMessage) and msg.content:
        with st.chat_message("assistant"):
            st.markdown(clean_markdown(msg.content))

# ---------------------------------------------------------
# 3. Role-Restricted Human-in-the-Loop Approval Gate
# ---------------------------------------------------------
if current_state.next and "human_approval" in current_state.next:
    if role == "admin":
        st.warning("⚠️ **Human-in-the-Loop Gate:** Treatment advice requires AgriCare Reviewer approval before publishing.")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("✅ Approve & Publish", type="primary"):
                agricare_graph.update_state(config, {"approved": True})
                for _ in agricare_graph.stream(None, config, stream_mode="values"):
                    pass
                st.rerun()
        with c2:
            if st.button("❌ Reject Draft"):
                agricare_graph.update_state(config, {"approved": False})
                for _ in agricare_graph.stream(None, config, stream_mode="values"):
                    pass
                st.rerun()
    else:
        st.info("⏳ **Pending Agronomist Review:** Your diagnosis draft has been queued for an AgriCare Admin to verify.")

if prompt := st.chat_input("Describe crop symptoms or ask an agronomy question..."):
    # Jis farmer ki thread khuli ho, context mein ussi ka farmer_id bhejein
    thread_owner_id = current_user_id
    if st.session_state.thread_id.startswith("user_") and "__" in st.session_state.thread_id:
        owner_str = st.session_state.thread_id.split("__", 1)[0].replace("user_", "")
        if owner_str.isdigit():
            thread_owner_id = int(owner_str)

    enriched = f"[Context: farmer_user_id={thread_owner_id}"
    if saved_img_paths:
        enriched += f", uploaded_image_paths={saved_img_paths}"
    enriched += f"]\n{prompt}"

    with st.chat_message("user"):
        st.markdown(prompt)
        if saved_img_paths:
            cols = st.columns(min(len(saved_img_paths), 5))
            for i, p in enumerate(saved_img_paths):
                cols[i % len(cols)].image(p, caption=f"Image {i+1}", use_container_width=True)

    with st.chat_message("assistant"):
        status_box = st.status("Agent planning & executing tools...", expanded=True)
        final_text = ""

        for event in agricare_graph.stream(
            {"messages": [HumanMessage(content=enriched)], "approved": False},
            config,
            stream_mode="updates"
        ):
            for node_name, node_out in event.items():
                status_box.write(f"**Step / Node:** `{node_name}`")
                if "todo_list" in node_out:
                    status_box.markdown("**Generated TodoList:**\n" + "\n".join([f"- {t}" for t in node_out["todo_list"]]))
                if "messages" in node_out:
                    for m in node_out["messages"]:
                        if hasattr(m, "tool_calls") and m.tool_calls:
                            for tc in m.tool_calls:
                                status_box.info(f"🔧 **Tool Call:** `{tc['name']}` | Args: `{tc['args']}`")
                        elif isinstance(m, ToolMessage):
                            status_box.success(f"📦 **Tool Output (`{m.name}`):** {m.content[:350]}...")
                        elif isinstance(m, AIMessage) and m.content:
                            final_text = m.content

        status_box.update(label="Execution complete", state="complete", expanded=False)
        if final_text:
            st.markdown(clean_markdown(final_text))
        st.rerun()