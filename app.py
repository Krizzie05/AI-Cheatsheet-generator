import os
import io
import json
import contextlib
import streamlit as st
from dotenv import load_dotenv
from typing import TypedDict, Annotated
import operator

# LangChain and Groq imports
from langchain_groq import ChatGroq
from langchain.tools import Tool

# LangGraph imports
from langgraph.graph import StateGraph, END

# Import your custom utility functions
from code_generator import generate_code_snippets
from pdf_utils import create_pdf, colors
from google_drive_utils import upload_file_to_drive

# --- 1. Define the State for the Graph ---
class GraphState(TypedDict):
    """Represents the state of our graph."""
    topic: str
    num_sections: int
    detail_level: str
    palette: dict
    generated_content: list
    local_pdf_path: str
    final_message: str

# --- 2. Define the Graph Nodes ---
def generate_snippets_node(state: GraphState) -> dict:
    """Generates code snippets and adds them to the state."""
    print("---NODE: GENERATING SNIPPETS---")
    topic = state["topic"]
    num_sections = state["num_sections"]
    content = generate_code_snippets(topic, num_sections)
    if not content:
        raise ValueError("Failed to generate code snippets.")
    return {"generated_content": content}

def create_pdf_node(state: GraphState) -> dict:
    """Creates a PDF from the generated content."""
    print("---NODE: CREATING PDF---")
    pdf_path = create_pdf(
        state["topic"],
        state["generated_content"],
        state["detail_level"],
        state["palette"]
    )
    return {"local_pdf_path": pdf_path}

def upload_to_drive_node(state: GraphState) -> dict:
    """Uploads the created PDF to Google Drive."""
    print("---NODE: UPLOADING TO DRIVE---")
    upload_result = upload_file_to_drive(state["local_pdf_path"])
    return {"final_message": upload_result}

# --- 3. Function to Create and Compile the Graphs ---
def create_graph_app(with_upload: bool = True):
    """Builds and compiles the LangGraph orchestrator."""
    workflow = StateGraph(GraphState)

    # Add the common nodes
    workflow.add_node("snippet_generator", generate_snippets_node)
    workflow.add_node("pdf_creator", create_pdf_node)

    # Define the core workflow
    workflow.set_entry_point("snippet_generator")
    workflow.add_edge("snippet_generator", "pdf_creator")

    # Conditionally add the upload node and its connections
    if with_upload:
        workflow.add_node("drive_uploader", upload_to_drive_node)
        workflow.add_edge("pdf_creator", "drive_uploader")
        workflow.add_edge("drive_uploader", END)
    else:
        # If no upload, the workflow ends after creating the PDF
        workflow.add_edge("pdf_creator", END)

    # Compile the graph into a runnable app
    return workflow.compile()

# --- 4. Streamlit UI ---
st.set_page_config(page_title="AI PDF Orchestrator", layout="wide")

# Load environment variables
load_dotenv()
if not os.getenv("GROQ_API_KEY"):
    st.error("GROQ_API_KEY not found in .env file.")
    st.stop()

st.title("🤖 AI PDF Orchestrator")
st.markdown("This app uses a **LangGraph** agent to generate a code cheatsheet, create a PDF, and optionally upload it to Google Drive.")

# Color Palettes
palettes = {
    "Slate & Sky": {"bg": colors.HexColor("#F8FAFC"), "border": colors.HexColor("#E2E8F0"), "text": colors.HexColor("#0F172A")},
    "Forest & Mint": {"bg": colors.HexColor("#F0FFF4"), "border": colors.HexColor("#9AE6B4"), "text": colors.HexColor("#2F855A")},
    "Crimson & Rose": {"bg": colors.HexColor("#FFF5F5"), "border": colors.HexColor("#FEB2B2"), "text": colors.HexColor("#9B2C2C")},
    "Midnight & Indigo": {"bg": colors.HexColor("#1A202C"), "border": colors.HexColor("#4A5568"), "text": colors.HexColor("#EBF4FF")},
}

# --- UI Sidebar for Inputs ---
with st.sidebar:
    st.header("⚙️ Cheatsheet Configuration")
    user_topic = st.text_input("Enter a Topic", "Advanced Python Decorators")
    detail_level = st.radio("Select Detail Level:", ("Basic", "Detailed", "Comprehensive"), index=1)
    color_choice = st.selectbox("Choose a Color Palette:", list(palettes.keys()))
    
    st.markdown("---")
    upload_to_drive = st.checkbox("Upload to Google Drive?", value=True)
    if upload_to_drive and not os.path.exists("credentials.json"):
        st.error("'credentials.json' not found. Please follow Google Drive API setup instructions to enable uploads.")
        st.stop()
        
    run_button = st.button("🚀 Run Orchestrator", type="primary", use_container_width=True)

# --- Main Logic ---
if run_button:
    if not user_topic:
        st.warning("Please enter a topic.")
    else:
        # Determine number of sections based on detail level
        if detail_level == "Basic": num_sections = 4
        elif detail_level == "Detailed": num_sections = 9
        else: num_sections = 16

        # Prepare the initial state for the graph
        initial_state = {
            "topic": user_topic,
            "num_sections": num_sections,
            "detail_level": detail_level,
            "palette": palettes[color_choice],
        }

        spinner_message = "Orchestrator is running..."
        if upload_to_drive:
            spinner_message += " Please check the console for the Google authentication pop-up on the first run."

        with st.spinner(spinner_message):
            # Create and run the appropriate graph app
            graph_app = create_graph_app(with_upload=upload_to_drive)
            
            # Capture the verbose output to display in the UI
            string_io = io.StringIO()
            with contextlib.redirect_stdout(string_io):
                try:
                    final_state = graph_app.invoke(initial_state)
                    # Set the final message based on whether the upload was performed
                    if upload_to_drive:
                        st.session_state.agent_result = final_state.get("final_message", "Upload complete.")
                    else:
                        st.session_state.agent_result = "PDF generated successfully. You can now download it below."
                    
                    # Store the local PDF path for the download button
                    st.session_state.pdf_path = final_state.get("local_pdf_path")
                    st.session_state.topic = user_topic

                except Exception as e:
                    st.session_state.agent_result = f"An error occurred: {e}"

            agent_log = string_io.getvalue()

            # Store results in session state
            st.session_state.agent_log = agent_log
            st.rerun()

# --- Display Results ---
if 'agent_result' in st.session_state:
    st.header("✅ Orchestration Complete")
    st.success(st.session_state.agent_result)

    # Display the download button if a PDF was created
    if 'pdf_path' in st.session_state and st.session_state.pdf_path and os.path.exists(st.session_state.pdf_path):
        with open(st.session_state.pdf_path, "rb") as pdf_file:
            st.download_button(
                label=f"Download {st.session_state.topic.replace(' ', '_')}.pdf",
                data=pdf_file,
                file_name=f"{st.session_state.topic.replace(' ', '_')}_cheatsheet.pdf",
                mime="application/octet-stream"
            )

    with st.expander("View Full Orchestration Log"):
        st.text_area("Node Execution Log", st.session_state.agent_log, height=400)
