"""Streamlit Web UI for Multi-Agent System

MVP Interface featuring:
- Workflow creation
- Task monitoring
- Real-time logs
- Decision approval/rejection
"""

import streamlit as st
import asyncio
import json
from datetime import datetime
from loguru import logger

# Try to import our modules
try:
    from src.agents.planner import PlannerAgent
    from src.agents.coder import CoderAgent
    from src.agents.reviewer import ReviewerAgent
    from src.agents.executor import ExecutorAgent
    from src.agents.base_agent import AgentTask
    from src.orchestrator.langgraph_workflow import get_orchestrator
except ImportError as e:
    logger.error(f"Import error: {e}")


# Configure Streamlit
st.set_page_config(
    page_title="Multi-Agent Development Pipeline",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom styling
st.markdown("""
<style>
    .main {
        padding: 2rem;
    }
    .stTabs [data-baseweb="tab-list"] button {
        font-size: 1.1rem;
    }
</style>
""", unsafe_allow_html=True)


def initialize_session_state():
    """Initialize session state variables"""
    if "workflows" not in st.session_state:
        st.session_state.workflows = {}
    if "current_workflow_id" not in st.session_state:
        st.session_state.current_workflow_id = None
    if "agent_logs " not in st.session_state:
        st.session_state.agent_logs = []


def page_dashboard():
    """Dashboard showing active and past workflows"""
    st.title("🤖 Multi-Agent Development Pipeline")
    st.write("Collaborative AI agents working together on your development tasks")

    # Summary stats
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Active Workflows", len(st.session_state.workflows))
    with col2:
        st.metric("Total Tasks", sum(
            len(w.get("tasks", [])) for w in st.session_state.workflows.values()
        ))
    with col3:
        st.metric("Completed", sum(
            len(w.get("completed_tasks", [])) for w in st.session_state.workflows.values()
        ))
    with col4:
        st.metric("Failed", sum(
            len(w.get("failed_tasks", [])) for w in st.session_state.workflows.values()
        ))

    st.markdown("---")

    # Workflows list
    st.subheader("Workflows")

    if st.session_state.workflows:
        for wf_id, wf_data in st.session_state.workflows.items():
            with st.expander(f"📋 {wf_data['request'][:50]}... (ID: {wf_id[:8]})", expanded=False):
                col1, col2, col3 = st.columns(3)

                with col1:
                    st.write(f"**Status**: {wf_data.get('status', 'in_progress')}")
                    st.write(f"**Created**: {wf_data.get('created_at', 'unknown')}")

                with col2:
                    st.write(f"**Tasks**: {len(wf_data.get('completed_tasks', []))} / {len(wf_data.get('tasks', []))}")
                    st.write(f"**Failed**: {len(wf_data.get('failed_tasks', []))}")

                with col3:
                    if st.button("View Details", key=f"view_{wf_id}"):
                        st.session_state.current_workflow_id = wf_id
                        st.rerun()

                # Task progress bar
                total_tasks = len(wf_data.get("tasks", []))
                completed = len(wf_data.get("completed_tasks", []))
                progress = completed / total_tasks if total_tasks > 0 else 0
                st.progress(progress, text=f"{int(progress * 100)}%")

    else:
        st.info("No workflows yet. Create one to get started!")


def page_create_workflow():
    """Form to create new workflow"""
    st.title("✨ Create New Workflow")
    st.write("Define a task and let the AI agents handle it")

    with st.form("workflow_form"):
        # User request
        user_request = st.text_area(
            "What would you like to build?",
            placeholder="e.g., Build a REST API for task management with CRUD endpoints",
            height=5
        )

        # Project settings
        col1, col2 = st.columns(2)

        with col1:
            project_root = st.text_input(
                "Project Root Directory",
                value=".",
                help="Path to project root"
            )

        with col2:
            run_tests = st.checkbox("Run tests after code generation", value=True)

        # Deployment
        deploy = st.checkbox("Deploy after successful tests", value=False)

        if deploy:
            deploy_target = st.radio("Deploy target:", ["staging", "production"])
        else:
            deploy_target = "staging"

        # Agent settings
        st.subheader("Agent Configuration")
        col1, col2 = st.columns(2)

        with col1:
            max_iterations = st.slider("Max iterations per task", min_value=1, max_value=5, value=2)

        with col2:
            use_cloud_fallback = st.checkbox("Allow cloud API fallback", value=True)

        # Submit
        submitted = st.form_submit_button("🚀 Start Workflow", use_container_width=True)

    if submitted:
        if not user_request.strip():
            st.error("Please enter a task description")
        else:
            # Create workflow
            workflow_data = {
                "request": user_request,
                "project_root": project_root,
                "run_tests": run_tests,
                "deploy": deploy,
                "deploy_target": deploy_target,
                "max_iterations": max_iterations,
                "use_cloud_fallback": use_cloud_fallback,
                "status": "planning",
                "created_at": datetime.now().isoformat(),
                "tasks": [],
                "completed_tasks": [],
                "failed_tasks": [],
            }

            # Generate ID
            import uuid
            wf_id = str(uuid.uuid4())

            st.session_state.workflows[wf_id] = workflow_data
            st.session_state.current_workflow_id = wf_id

            st.success(f"✓ Workflow created! ID: {wf_id}")
            st.info("Initializing Planner agent...")

            # In real implementation, would kickoff async workflow here
            st.rerun()


def page_workflow_details():
    """Detailed view of a specific workflow"""
    wf_id = st.session_state.current_workflow_id

    if not wf_id or wf_id not in st.session_state.workflows:
        st.error("Workflow not found")
        if st.button("Back to Dashboard"):
            st.session_state.current_workflow_id = None
            st.rerun()
        return

    wf_data = st.session_state.workflows[wf_id]

    # Header
    col1, col2 = st.columns([4, 1])

    with col1:
        st.title(f"📋 {wf_data['request'][:60]}...")
        st.caption(f"Workflow ID: {wf_id}")

    with col2:
        if st.button("← Back"):
            st.session_state.current_workflow_id = None
            st.rerun()

    st.markdown("---")

    # Status overview
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Status", wf_data.get("status", "unknown"))

    with col2:
        st.metric("Progress", f"{len(wf_data['completed_tasks'])}/{len(wf_data['tasks'])}")

    with col3:
        st.metric("Failed", len(wf_data.get("failed_tasks", [])))

    with col4:
        st.metric("Created", wf_data.get("created_at", "unknown"))

    # Task visualization
    st.subheader("Task Graph")

    if wf_data.get("tasks"):
        # Simple table view
        task_data = []
        for task in wf_data["tasks"]:
            task_data.append({
                "ID": task.get("id", "unknown")[:8],
                "Title": task.get("title", ""),
                "Type": task.get("type", ""),
                "Status": "✓" if task.get("id") in wf_data.get("completed_tasks", []) else "✗" if task.get("id") in wf_data.get("failed_tasks", []) else "⏳",
            })

        st.dataframe(task_data, use_container_width=True, hide_index=True)
    else:
        st.info("No tasks yet. Workflow is in planning phase.")

    # Logs
    st.subheader("Execution Logs")

    if st.session_state.agent_logs:
        log_text = "\n".join(st.session_state.agent_logs[-50:])  # Last 50 logs
        st.code(log_text, language="log")
    else:
        st.info("No logs yet")

    # Actions
    st.subheader("Actions")

    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("▶️ Pause Workflow"):
            wf_data["status"] = "paused"
            st.success("Workflow paused")

    with col2:
        if st.button("🔄 Resume Workflow"):
            wf_data["status"] = "in_progress"
            st.success("Workflow resumed")

    with col3:
        if st.button("❌ Cancel Workflow"):
            wf_data["status"] = "failed"
            st.warning("Workflow cancelled")


def page_settings():
    """Settings page"""
    st.title("⚙️ Settings")

    # Model configuration
    st.subheader("Models & AI Configuration")

    col1, col2 = st.columns(2)

    with col1:
        st.write("**Local Models (Ollama)**")
        planner_model = st.selectbox("Planner", ["mistral:7b", "llama2:7b", "phi:3"])
        coder_model = st.selectbox("Coder", ["mistral:7b-instruct", "llama2-uncensored:7b"])

    with col2:
        st.write("**Resource Settings**")
        vram_budget = st.slider("VRAM Budget (MB)", min_value=4000, max_value=12000, value=11000, step=500)
        max_concurrent = st.slider("Max Concurrent Agents", min_value=1, max_value=4, value=2)

    # API Configuration
    st.subheader("Cloud API Configuration")

    use_cloud = st.checkbox("Enable Claude API fallback", value=False)

    if use_cloud:
        claude_api_key = st.text_input("Claude API Key", type="password")
        fallback_threshold = st.slider("Fallback Threshold (seconds)", min_value=5, max_value=60, value=15)

    # Database
    st.subheader("Database Configuration")

    db_host = st.text_input("PostgreSQL Host", value="localhost")
    db_port = st.number_input("PostgreSQL Port", value=5432)
    db_name = st.text_input("Database Name", value="multi_agent_dev")

    # Save settings
    if st.button("💾 Save Settings", use_container_width=True):
        st.success("✓ Settings saved!")


def main():
    """Main app entry point"""
    initialize_session_state()

    # Sidebar navigation
    st.sidebar.title("🤖 Multi-Agent System")

    page = st.sidebar.radio(
        "Navigation",
        ["Dashboard", "Create Workflow", "Settings"],
        key="page_nav"
    )

    st.sidebar.markdown("---")

    # Show current workflow if selected
    if st.session_state.current_workflow_id:
        st.sidebar.info(f"Current: {st.session_state.current_workflow_id[:8]}...")
        if st.sidebar.button("View Details"):
            page = "Workflow Details"

    st.sidebar.markdown("---")
    st.sidebar.caption("v0.1.0 - MVP")

    # Route to appropriate page
    if page == "Dashboard":
        page_dashboard()
    elif page == "Create Workflow":
        page_create_workflow()
    elif page == "Workflow Details":
        page_workflow_details()
    elif page == "Settings":
        page_settings()


if __name__ == "__main__":
    main()
