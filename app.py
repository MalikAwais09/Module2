import streamlit as st
import os
import time
from dotenv import load_dotenv
from embedder import CodeEmbedder
from ingestor import fetch_repo_content, chunk_content, get_latest_commit
from chat_agent import get_answer
from history_manager import load_chat, save_chat, get_repo_list, load_last_commit, save_last_commit

# Load environment variables
load_dotenv()

st.set_page_config(page_title="Chat with your Codebase", page_icon="💻")

st.title("💻 Chat with your Codebase")

# --- Initialization Logic ---

# 1. Restore synced repos from disk so they survive refresh
if "synced_repos" not in st.session_state:
    st.session_state.synced_repos = get_repo_list()

if "messages" not in st.session_state:
    st.session_state.messages = []

def load_history():
    """Callback to load chat history for the selected repo."""
    # This runs BEFORE the script reruns or continues, updating state immediately upon selection change
    if "active_repo_selection" in st.session_state:
        repo = st.session_state.active_repo_selection
        if repo:
            st.session_state.messages = load_chat(repo)

# 2. Check on Startup: Ensure history is loaded and check for UPDATES
if "active_repo_selection" in st.session_state and st.session_state.active_repo_selection:
    current_repo = st.session_state.active_repo_selection
    
    # Load history if empty (first load)
    if not st.session_state.messages:
        st.session_state.messages = load_chat(current_repo)

    # AUTO-DETECT PUSH LOGIC
    # Only check if we haven't already checked this session? 
    # Or check every time? checking every time might be slow if API is slow.
    # But user requested "On every page load".
    # We can use a session_state flag to avoid re-checking strictly on every interaction, but page reload clears session state unless we are talking about full reload.
    # Streamlit re-runs script on interaction. We don't want to check on every keystroke.
    # So we check if 'last_checked_repo' != current_repo OR if it's a fresh load.
    
    should_check = False
    if "last_checked_repo" not in st.session_state:
        should_check = True
    elif st.session_state.last_checked_repo != current_repo:
        should_check = True
        
    if should_check:
        st.session_state.last_checked_repo = current_repo
        
        with st.spinner(f"Checking {current_repo} for updates..."):
            latest_sha = get_latest_commit(current_repo)
            last_synced_sha = load_last_commit(current_repo)
            
            if latest_sha and latest_sha != last_synced_sha:
                status_msg = st.empty()
                status_msg.info("New push detected! Auto-updating context... 🚀")
                
                try:
                    # Re-run ingestion
                    repo_files = fetch_repo_content(current_repo)
                    if repo_files:
                        all_chunks = []
                        for file_data in repo_files:
                            file_chunks = chunk_content(file_data)
                            all_chunks.extend(file_chunks)
                        
                        if all_chunks:
                            embedder = CodeEmbedder()
                            # This will now clear old data first
                            embedder.embed_and_store(all_chunks, current_repo)
                            
                            # Update commit hash
                            save_last_commit(current_repo, latest_sha)
                            
                            status_msg.success("Context updated successfully!")
                            time.sleep(2)
                            status_msg.empty()
                except Exception as e:
                    st.error(f"Auto-update failed: {e}")

# Sidebar for Repository Sync and Selection
with st.sidebar:
    st.header("Repository Settings")
    
    # Sync New Repo
    new_repo_input = st.text_input("Sync New Repository", placeholder="owner/repo")
    
    if st.button("Sync Repository"):
        if not new_repo_input:
            st.error("Please enter a repository name.")
        else:
            try:
                # Clean name for consistency
                clean_name = new_repo_input.split('github.com/')[-1].strip().rstrip('/')
                if clean_name.endswith(".git"):
                    clean_name = clean_name[:-4]

                with st.spinner(f"Fetching content from {clean_name}..."):
                    repo_files = fetch_repo_content(clean_name)
                    
                if not repo_files:
                     st.warning("No text files found in the repository.")
                else:
                    with st.spinner("Chunking content..."):
                        all_chunks = []
                        for file_data in repo_files:
                            file_chunks = chunk_content(file_data)
                            all_chunks.extend(file_chunks)
                    
                    st.success(f"Found {len(repo_files)} files and created {len(all_chunks)} chunks.")
                    
                    if all_chunks:
                        with st.spinner(f"Embedding {len(all_chunks)} chunks... This may take a moment."):
                             embedder = CodeEmbedder()
                             embedder.embed_and_store(all_chunks, clean_name)
                        
                        # Save commit SHA on initial sync too
                        latest_sha = get_latest_commit(clean_name)
                        if latest_sha:
                            save_last_commit(clean_name, latest_sha)

                        st.success("Repository successfully synced!")
                        
                        # Add to synced repos if new
                        if clean_name not in st.session_state.synced_repos:
                            st.session_state.synced_repos.append(clean_name)
                        
                        # Trigger immediate selection update
                        st.session_state.active_repo_selection = clean_name
                        load_history() # Ensure history is init for new repo
                        st.rerun()

            except ValueError as ve:
                st.error(f"Sync failed: {ve}")
            except RuntimeError as re:
                st.error(f"Runtime Error: {re}")
            except Exception as e:
                st.error(f"An unexpected error occurred: {e}")

    # Active Repo Selector
    st.markdown("---")
    st.subheader("Active Repositories")
    
    selected_repo = None
    if st.session_state.synced_repos:
        selected_repo = st.selectbox(
            "Select a repository to chat with:",
            st.session_state.synced_repos,
            key="active_repo_selection",
            on_change=load_history
        )
        if selected_repo:
            st.caption("History loaded from disk ✅")
    else:
        st.info("Sync a repository above to start chatting.")

# Main Chat Interface
if selected_repo:
    st.subheader(f"Chatting with: {selected_repo}")
    
    # Display chat history
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # Chat input
    if prompt := st.chat_input("Ask a question about the code..."):
        # Add user message to state and display
        st.session_state.messages.append({"role": "user", "content": prompt})
        
        # INSTANT SAVE: User message
        save_chat(selected_repo, st.session_state.messages)
        
        with st.chat_message("user"):
            st.markdown(prompt)
        
        # Get answer from chat agent
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                # Pass repo_name and history
                response = get_answer(prompt, selected_repo, st.session_state.messages)
                st.markdown(response)
        
        # Add assistant response to state
        st.session_state.messages.append({"role": "assistant", "content": response})
        
        # INSTANT SAVE: Assistant message
        save_chat(selected_repo, st.session_state.messages)
        
else:
    st.write("👈 Please sync or select a repository from the sidebar to begin.")


#  Pushing to GitHub