import streamlit as st
import pandas as pd
def inject_auth_css():
    st.markdown("""
        <style>
        html, body {
            margin: 0;
            padding: 0;
            overflow-x: hidden;
            font-family: 'Segoe UI', sans-serif;
        }

        .stApp {
            background: transparent;
        }

        .bg-container {
            position: fixed;
            top: 0;
            left: 0;
            height: 100%;
            width: 100%;
            z-index: -1;
        }

        .bg-container img {
            object-fit: cover;
            width: 100%;
            height: 100%;
            opacity: 0.25;
            filter: blur(6px) brightness(1.1);
        }

        .auth-box {
            background-color: rgba(255, 255, 255, 0.92);
            padding: 2rem;
            border-radius: 18px;
            box-shadow: 0 8px 20px rgba(0,0,0,0.15);
            max-width: 400px;
            margin: 8vh auto;
        }

        @media screen and (max-width: 600px) {
            .auth-box {
                width: 90% !important;
                padding: 1.5rem;
                margin: 5vh auto;
                border-radius: 12px;
            }

            .auth-title {
                font-size: 1.4rem !important;
            }

            .stTextInput > div > input {
                font-size: 16px !important;
            }

            button[kind="primary"] {
                font-size: 16px !important;
                padding: 0.6rem 1.2rem !important;
            }
        }

        .auth-title {
            text-align: center;
            font-size: 2rem;
            margin-bottom: 1.2rem;
            font-weight: 700;
            color: #333;
        }
        </style>
    """, unsafe_allow_html=True)

    st.markdown("""
        <div class="bg-container">
            <img src="https://images.unsplash.com/photo-1503264116251-35a269479413?auto=format&fit=crop&w=1950&q=80" />
        </div>
    """, unsafe_allow_html=True)


def render_guided_tour():
    inject_auth_css()
    st.title("Welcome to the Data2Decision")

    # --- Intro ---
    st.markdown("""
    ### Why Data2Decision?
    Every business drowns in **structured data** — sales numbers, customer records, operations logs.  
    The challenge? **Turning raw data into decisions.**  

    **Data2Decision** helps you:  
    - Explore datasets without coding  
    - Compare multiple datasets side by side  
    - Train predictive models automatically  
    - Extract **LLM-powered insights** (trends, anomalies, correlations)  
    - Present results in **dashboards, PDFs, or PowerPoints**  

    Think of it as your **analyst + data scientist + storyteller in one platform**.
    """)

    # --- Overview Table ---
    st.markdown("### The Workflow at a Glance")
    table_data = [
        ["Data Info & EDA", "Single / Comparison", 
         "Summarize data, find missing values, align schemas", 
         "Solve: messy data, schema mismatches"],
        ["ML Model Training", "Single / Comparison", 
         "Auto problem detection, train models, SHAP interpretation", 
         "Solve: picking the right model & explaining results"],
        ["Insights", "Single / Comparison", 
         "LLM detects trends, anomalies, correlations", 
         "Solve: extracting meaning from raw numbers"],
        ["Visualizations", "Single / Comparison", 
         "Interactive charts, side-by-side comparisons", 
         "Solve: spotting patterns & communicating clearly"],
        ["Dashboard & Export", "Single / Comparison", 
         "Compile results, export to PDF", 
         "Solve: presenting findings to stakeholders"]
    ]
    st.table(table_data)

    # --- Workflow Steps ---
    with st.expander("Step 1: Data Info & EDA"):
        st.markdown("""
        **The Problem:** Datasets are often messy — missing values, inconsistent formats, mismatched schemas.  
        **How Data2Decision Helps:**  
        - **Single dataset:** View summaries, detect missing values/outliers, select relevant columns.  
        - **Comparison:** Align multiple datasets, detect schema mismatches, harmonize for fair comparison.  

        You start with **clean, structured, analysis-ready data**.
        """)

    with st.expander("Step 2: ML Model Training & Evaluation"):
        st.markdown("""
        **The Problem:** Choosing the right model is hard — regression, classification, clustering? Which performs best?  
        **How Data2Decision Helps:**  
        - Auto-detects the **problem type**.  
        - Trains multiple models & compares performance.  
        - Uses **SHAP** to explain which features matter most.  
        - Works across **multiple datasets** for cross-comparison.  

        You quickly identify the **best model with interpretable results**.
        """)

    with st.expander("Step 3: Insights"):
        st.markdown("""
        **The Problem:** Large tables of numbers don’t tell a story. Stakeholders want answers, not raw data.  
        **How Data2Decision Helps:**  
        - LLM highlights **trends, anomalies, and correlations**.  
        - In comparison mode, shows **differences, risks, or improvements** across datasets.  

        Transforms raw metrics into **clear, decision-ready insights**.
        """)

    with st.expander("Step 4: Visualizations"):
        st.markdown("""
        **The Problem:** Insights need visuals to stick. Patterns often hide until you *see* them.  
        **How Data2Decision Helps:**  
        - Generate interactive charts (bar, line, scatter, box, pie).  
        - Compare datasets side by side or overlay trends.  

        You get **data storytelling tools** that make patterns obvious.
        """)

    with st.expander("Step 5: Dashboard & Export"):
        st.markdown("""
        **The Problem:** Great analysis is wasted if you can’t share it clearly.  
        **How Data2Decision Helps:**  
        - Compiles insights, visuals, and models into a **business-ready dashboard**.  
        - Export directly to **PDF or PowerPoint** for presentations.  
        - Comparative dashboards highlight key differences.  

        You deliver **executive-ready reports** without extra effort.
        """)

    # --- Closing ---
    st.success("You’re ready! Each tab solves a real-world problem — from cleaning messy data to delivering polished reports.")
    if st.button("Go to Dashboard"):
        st.query_params.update(page="Dashboard")
        st.rerun()
