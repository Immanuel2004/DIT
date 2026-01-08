import streamlit as st
import os
import pandas as pd
import numpy as np

import re
import json
from utils.column_selector import get_important_columns
from utils.visualizer import guess_and_generate_chart
from utils.visualizer import visualize_from_llm_response
from utils.insight_suggester import generate_insights, generate_insight_suggestions
from utils.llm_selector import get_llm
from utils.chat_handler import handle_user_query_dynamic
from utils.error_handler import safe_llm_call
from utils.pdf_exporter import generate_pdf_report, export_to_pptx
from utils.ml_engine import save_trained_model,run_ml,explain_model
import plotly.express as px
from sklearn.impute import SimpleImputer
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
import shap


# from mongo_db.mongo_handler import save_chat,load_user_chats 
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



def render_single_tabs():
    inject_auth_css()

    if st.session_state.get("current_session") is None:
        st.info("Please upload a dataset to continue.")
        return
    
    email = st.session_state.get("email") or st.session_state.get("username")

    if not email:
        st.warning("Please login to view your history.")
        return
    else:
        st.success(f"Logged in as {email}")

    session = st.session_state["dataset_sessions"][st.session_state["current_session"]]
    df = session["df"]
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Data Information & EDA",         
    "ML Model Training & Evaluation", 
    "Insights",              
    "Model Visualizations",          
    "Business Dashboard & Export"    
])


    with tab1:
        st.header("Dataset Summary & Column Selection")
        
        with st.container(border=True):
            col1, col2, col3 = st.columns(3)
            col1.metric("Total Rows", df.shape[0])
            col2.metric("Total Columns", df.shape[1])
            col3.metric("Memory Usage (MB)", round(df.memory_usage(deep=True).sum() / 1024 / 1024, 2))

        st.subheader("Dataset Preview")
        sample_rows = st.slider("Preview Rows Limit", 0, 100, 10, key="sample_rows_single")
        st.dataframe(df.head(sample_rows), use_container_width=True)

        st.subheader("Intelligent Column Selection")
        st.info("The system automatically selects the most relevant columns for analysis. You can modify this selection below.")
        
        # Ensure we don't re-run the intense AI selection on every rerun if already done
        if "ai_suggested_columns" not in session:
             with st.spinner("AI is analyzing columns..."):
                try:
                    # Taking a subset for prompt efficiency
                    preview_csv = df.head(10).to_csv(index=False)
                    suggested_cols = get_important_columns(preview_csv, "groq")
                    # Clean up suggested columns
                    suggested_cols = [c.strip() for c in suggested_cols if c.strip() in df.columns]
                    session["ai_suggested_columns"] = suggested_cols
                except Exception as e:
                    st.warning(f"AI Column selection failed: {e}. Defaulting to all columns.")
                    session["ai_suggested_columns"] = df.columns.tolist()

        important_cols = session["ai_suggested_columns"]
        
        user_selected_cols = st.multiselect(
            "Select Columns for Analysis", 
            df.columns.tolist(), 
            default=important_cols,
            key="single_col_select"
        )

        final_cols = list(set(user_selected_cols))
        session["column_selection"] = final_cols

        st.write(f"**{len(final_cols)} Columns Selected:**")
        st.code(", ".join(final_cols))
        
        st.markdown("#### Selected Data Preview")
        st.dataframe(df[final_cols].head(5), use_container_width=True)


    with tab2:
        st.header("ML Model Training & Evaluation")
        
        col1, col2 = st.columns(2)
        with col1:
            target_col = st.selectbox("Select Target Column", df.columns, key="ml_target")
        with col2:
            problem_type = st.selectbox("Problem Type", ["Classification", "Regression"], key="ml_type")

        model_options = ["Random Forest", "Logistic Regression"] if problem_type == "Classification" else ["Random Forest", "Linear Regression"]
        model_name = st.selectbox("Select Model", model_options, key="ml_model")

        if st.button("Train Model", key="train_btn"):
            with st.spinner("Training Model..."):
                # Simple heuristic to determine if classification is valid
                if problem_type == "Classification" and df[target_col].nunique() > 20: 
                     st.warning("Selected target has many unique values for classification. Switching to Regression might be better, or ensure this is categorical.")
                
                results = run_ml(df, target_col, problem_type.lower(), model_name)

            if "error" in results:
                st.error(results["error"])
            else:
                st.success("Model Trained Successfully!")
                st.session_state["trained_model"] = results

                # Metrics
                st.subheader("Model Performance")
                st.json(results["metrics"])

                # SHAP
                st.subheader("Feature Importance")
                explainer, shap_values = explain_model(results["model"], results["X_train"], results["X_test"])
                
                if shap_values is not None:
                   import matplotlib.pyplot as plt
                   try:
                       fig_shap, ax = plt.subplots()
                       # Handle different shap_values structures (list for classification vs array for regression)
                       if isinstance(shap_values, list):
                            shap.summary_plot(shap_values[1], results["X_test"], show=False) # Class 1
                       else:
                            shap.summary_plot(shap_values, results["X_test"], show=False)
                       st.pyplot(fig_shap)
                   except Exception as e:
                       st.warning(f"Could not render SHAP plot: {e}")
                
                if st.button("Save Model"):
                    path = save_trained_model(results["model"])
                    st.success(f"Model saved to {path}")

                st.divider()
                st.divider()
                st.subheader("What-If Simulator")
                st.info("Adjust the feature values below to simulate a new prediction.")
                
                # --- What-If Simulator ---
                # Create input widgets for each feature in X_test
                input_data = {}
                X_template = results["X_test"].iloc[0] # Use first row as template for types
                
                sim_col1, sim_col2 = st.columns(2)
                cols = results["feature_names"]
                
                for i, col in enumerate(cols):
                    # Distribute inputs across 2 columns
                    with (sim_col1 if i % 2 == 0 else sim_col2):
                        # check type
                        if pd.api.types.is_numeric_dtype(results["X_test"][col]):
                            min_val = float(results["X_test"][col].min())
                            max_val = float(results["X_test"][col].max())
                            mean_val = float(results["X_test"][col].mean())
                            input_data[col] = st.slider(f"{col}", min_val, max_val, mean_val, key=f"sim_{col}")
                        else:
                            # For categorical encoded columns, this might be tricky without the original encoder.
                            # Assuming numeric input for now as current preprocess encodes everything to numbers.
                            # Ideally, we would map back to original labels if we stored them.
                            # For now, treat as numeric input (LabelEncoded)
                            min_val = float(results["X_test"][col].min())
                            max_val = float(results["X_test"][col].max())
                            input_data[col] = st.slider(f"{col} (Encoded)", min_val, max_val, min_val, key=f"sim_{col}")

                # Create DF for prediction
                sim_df = pd.DataFrame([input_data])
                
                # Real-time Prediction
                try:
                    prediction = results["model"].predict(sim_df)[0]
                    st.markdown("### Simulated Prediction:")
                    
                    if problem_type == "Classification":
                         st.metric("Predicted Class", f"{prediction}")
                         if hasattr(results["model"], "predict_proba"):
                             probs = results["model"].predict_proba(sim_df)
                             st.write("Probability Distribution:", probs)
                    else:
                         st.metric("Predicted Value", f"{prediction:.4f}")
                         
                except Exception as e:
                    st.error(f"Simulation failed: {e}")

    with tab3:
        st.header("Insights & Advanced Analysis")
        
        # --- Auto-Segmentation Section ---
        with st.container(border=True):
             st.subheader("Smart Segmentation (Auto-Clustering)")
             c_seg1, c_seg2 = st.columns([1, 3])
             with c_seg1:
                 st.info("Automatically group your data into clusters to find hidden patterns.")
                 run_seg = st.button("Run Auto-Segmentation", key="run_segmentation", use_container_width=True)
             
             with c_seg2:
                if run_seg:
                    with st.spinner("Clustering data..."):
                        try:
                            # Select numeric features for clustering
                            num_df = df.select_dtypes(include=[np.number]).dropna()
                            if num_df.shape[1] < 2:
                                st.warning("Need at least 2 numeric columns for clustering.")
                            else:
                                # Standardize (simple) and K-Means
                                k = 4
                                kmeans = KMeans(n_clusters=k, random_state=42)
                                clusters = kmeans.fit_predict(num_df)
                                
                                # PCA for 2D visualization
                                pca = PCA(n_components=2)
                                components = pca.fit_transform(num_df)
                                
                                cluster_df = pd.DataFrame(components, columns=["PCA1", "PCA2"])
                                cluster_df["Cluster"] = clusters.astype(str)
                                
                                fig_cluster = px.scatter(cluster_df, x="PCA1", y="PCA2", color="Cluster", 
                                                        title=f"Automatic Segmentation (K={k})", template="plotly_white")
                                st.plotly_chart(fig_cluster, use_container_width=True)
                        except Exception as e:
                            st.error(f"Segmentation failed: {e}")

        st.divider()

        st.subheader("AI Insights Generation")
        
        # Layout: Insights Display (Left, Wider) | Suggestion Panel (Right, Narrower)
        col_left, col_right = st.columns([2.5, 1], gap="medium")

        with col_left:
            st.markdown("#### Generated Insights Results")
            if session["selected_insight_results"]:
                for idx, insight in enumerate(session["selected_insight_results"][::-1]):
                    with st.container(border=True):
                        st.markdown(f"**Q: {insight['question']}**")
                        st.markdown(insight["result"])
                        fig = guess_and_generate_chart(df, insight["result"])
                        if fig:
                            st.plotly_chart(fig, use_container_width=True, key=f"insight_chart_{idx}")
            else:
                st.info("Select an insight question from the panel on the right to view analysis here.")
        with col_right:
            st.markdown("#### Insight Categories")
            with st.container(border=True): # Wrap suggestions in a clean box
                 if "open_category_index_single" not in st.session_state:
                    st.session_state["open_category_index_single"] = None
            
                 if not session["insight_categories"]:
                    try:
                        preview = df
                        llm = get_llm("groq")

                        prompt = f"""
                        You are provided with a dataset preview and some representative sample rows.
                        {preview}

                        Please generate 5-6 analytical insight categories with 4-6 detailed questions each.
                        Return strictly in JSON format:
                        [
                            {{"title": "Category Name", "questions": ["Question 1", "Question 2", "Question 3"]}},
                            ...
                        ]
                        """

                        response = llm(prompt)
                        if hasattr(response, "content"):
                            response = response.content

                        json_string = re.search(r"\[.*\]", response, re.DOTALL).group(0)
                        categories = json.loads(json_string)
                        session["insight_categories"] = categories
                        st.toast("Categories loaded successfully.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Insight suggestion failed: {e}")
                        session["insight_categories"] = []

                 for idx, category in enumerate(session["insight_categories"]):
                    expanded = st.session_state["open_category_index_single"] == idx
                    with st.expander(f"{category['title']}", expanded=expanded):
                        for question in category["questions"]:
                            if st.button(f"{question}", key=f"insight_{idx}_{question}"):
                                try:
                                    result = generate_insights(df, question, "groq")
                                    session["selected_insight_results"].append({"question": question, "result": result})

                                    # 🔄 Sync with st.session_state so PDF export picks it up
                                    st.session_state["selected_insight_results"] = session["selected_insight_results"]

                                    st.session_state["open_category_index_single"] = idx
                                    st.rerun()
                                except Exception as e:
                                     st.error(f"Insight generation failed: {e}")
            st.markdown("</div>", unsafe_allow_html=True)
    with tab4:
        st.header("Visualizations")

        if not session.get("column_selection"):
            st.warning("Please select columns in Tab 1 to visualize.")
            st.stop()

        x_axis = st.selectbox("Select X-Axis", session["column_selection"], key="single_visual_x")
        y_axis = st.selectbox("Select Y-Axis", session["column_selection"], key="single_visual_y")
        chart_type = st.selectbox("Chart Type", ["bar", "line", "scatter", "box", "violin", "area", "pie"], key="single_visual_chart")

        if x_axis and y_axis:
            try:
                llm_response = {"chart_type": chart_type, "x": x_axis, "y": y_axis, "group_by": None}
                fig, explanation = visualize_from_llm_response(df, f"{x_axis} vs {y_axis}", llm_response)
                if fig:
                    st.plotly_chart(fig, use_container_width=True)
                    session["visualization_history"].append(f"{chart_type} chart: {x_axis} vs {y_axis}")
                    st.caption(explanation)
            except Exception as e:
                st.error(f"Visualization failed: {e}")

    st.markdown("---")
    with st.expander("Talk with your Dataset.", expanded=True):
        st.markdown(
            """
            <style>
            .chat-container {
                max-height: 420px;
                overflow-y: auto;
                padding: 1rem;
                display: flex;
                flex-direction: column;
                gap: 1rem;
                background-color: rgba(240, 240, 240, 0.05);
                border-radius: 12px;
            }

            .chat-row {
                display: flex;
                flex-direction: column;
                max-width: 85%;
            }

            .chat-row.user {
                align-self: flex-end;
                text-align: right;
            }

            .chat-row.assistant {
                align-self: flex-start;
                text-align: left;
            }

            .chat-label {
                font-weight: bold;
                font-size: 0.85rem;
                margin-bottom: 0.25rem;
                color: #bbb;
            }

            .chat-bubble {
                padding: 0.75rem 1rem;
                border-radius: 12px;
                background-color: rgba(255, 255, 255, 0.06);
                color: white;
                word-wrap: break-word;
            }

            .chat-row.user .chat-bubble {
                background-color: rgba(180, 220, 255, 0.1);
            }
            </style>
            """,
            unsafe_allow_html=True,
        )

        if "chat_history" not in st.session_state:
            st.session_state.chat_history =  []

        with st.container():
            for msg in st.session_state.chat_history:
                if "user" in msg:
                    st.markdown(
                        f"""
                        <div class="chat-row user">
                            <div class="chat-label">User</div>
                            <div class="chat-bubble">{msg["user"]}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                if "assistant" in msg:
                    response = msg["assistant"].get("response", msg["assistant"])
                    st.markdown(
                        f"""
                        <div class="chat-row assistant">
                            <div class="chat-label">AI</div>
                            <div class="chat-bubble">{response}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    
                    if "chart" in msg["assistant"]:
                        chart_type = msg["assistant"]["chart"]["type"]
                        data = msg["assistant"]["chart"]["data"]
                        x_col = msg["assistant"]["chart"].get("x")
                        y_col = msg["assistant"]["chart"].get("y")
                        chart_df = pd.DataFrame(data)

                        if chart_type == "bar":
                            st.bar_chart(chart_df.set_index(x_col)[y_col])
                        elif chart_type == "line":
                            st.line_chart(chart_df.set_index(x_col)[y_col])
                        elif chart_type == "pie":
                            fig = px.pie(chart_df, names=x_col, values=y_col, title="Pie Chart")
                            st.plotly_chart(fig, use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)

        user_prompt = st.chat_input("Ask a question about your dataset...")
        if user_prompt:
            st.session_state.chat_history.append({"user": user_prompt})
            # save_chat(st.session_state.username, "user", user_prompt)

            with st.spinner("Thinking..."):
                result = safe_llm_call(handle_user_query_dynamic, user_prompt, df, "groq", default={"response": "No response."})

            st.session_state.chat_history.append({"assistant": result})
            # save_chat(st.session_state.username, "ai", result["response"])

            st.rerun()
        
        # --- Overview Section ---
    with tab5:
        st.header('Business Dashboard & Export')
        
        # --- Overview Section ---
        st.subheader("Dataset Overview & Health")
        
        # Calculate Data Quality metrics
        missing_pct = df.isnull().mean().mean() * 100
        duplicate_pct = df.duplicated().mean() * 100
        
        # Simple DQI Score (100 - penalties)
        dqi_score = 100 - (missing_pct * 0.5) - (duplicate_pct * 0.5)
        
        with st.container(border=True):
            k1, k2, k3, k4, k5 = st.columns(5)
            k1.metric("Total Rows", df.shape[0])
            k2.metric("Total Columns", df.shape[1])
            k3.metric("Missing Values", f"{df.isnull().sum().sum()} ({missing_pct:.1f}%)")
            k4.metric("Duplicates", f"{df.duplicated().sum()} ({duplicate_pct:.1f}%)")
            k5.metric("Quality Score", f"{dqi_score:.1f}/100")
            
            st.progress(max(0, min(100, int(dqi_score))), text="Overall Data Health")
        
        # --- Time Series / Date Analysis (if applicable) ---
        date_cols = df.select_dtypes(include=['datetime', 'object']).columns
        potential_dates = []
        for col in date_cols:
             if "date" in col.lower() or "time" in col.lower() or "year" in col.lower():
                  potential_dates.append(col)
        
        if potential_dates:
             st.divider()
             st.subheader("Temporal Trends")
             selected_date = st.selectbox("Select Date Column", potential_dates, key="dash_date_col")
             try:
                 df[selected_date] = pd.to_datetime(df[selected_date], errors='coerce')
                 numeric_cols = df.select_dtypes(include=[np.number]).columns
                 if not numeric_cols.empty:
                     trend_target = st.selectbox("Select Metric to Trend", numeric_cols, key="dash_trend_target")
                     trend_df = df.groupby(df[selected_date].dt.to_period("M"))[trend_target].sum().reset_index()
                     trend_df[selected_date] = trend_df[selected_date].dt.to_timestamp()
                     
                     fig_trend = px.line(trend_df, x=selected_date, y=trend_target, title=f"Trend of {trend_target} over Time")
                     st.plotly_chart(fig_trend, use_container_width=True)
             except Exception as e:
                 st.caption(f"Could not parse dates automatically: {e}")

        # --- Distribution Analysis ---
        st.divider()
        c1, c2 = st.columns(2)
        
        with c1:
             st.subheader("Distribution Analysis")
             numeric_cols = df.select_dtypes(include=[np.number]).columns
             if not numeric_cols.empty:
                 dist_col = st.selectbox("Select Numeric Column", numeric_cols, key="dash_dist_col")
                 c1A, c1B = st.columns(2)
                 
                 with c1A:
                    fig_hist = px.histogram(df, x=dist_col, title=f"Histogram of {dist_col}")
                    st.plotly_chart(fig_hist, use_container_width=True)
                 with c1B:
                    fig_box = px.box(df, y=dist_col, title=f"Boxplot of {dist_col}")
                    st.plotly_chart(fig_box, use_container_width=True)
             else:
                 st.info("No numeric columns found.")

        with c2:
             st.subheader("Categorical Distribution")
             cat_cols = df.select_dtypes(include=['object', 'category']).columns
             if not cat_cols.empty:
                 cat_col = st.selectbox("Select Categorical Column", cat_cols, key="dash_cat_col")
                 top_n = st.slider("Top N Categories", 5, 20, 10, key="dash_cat_topn")
                 counts = df[cat_col].value_counts().nlargest(top_n).reset_index()
                 counts.columns = [cat_col, "Count"]
                 fig_bar = px.bar(counts, x=cat_col, y="Count", title=f"Top {top_n} {cat_col} Distribution", color="Count")
                 st.plotly_chart(fig_bar, use_container_width=True)
             else:
                 st.info("No categorical columns found.")

        # --- Missing Values Heatmap / Analysis ---
        if df.isnull().sum().sum() > 0:
            st.divider()
            st.subheader("Missing Values Analysis")
            missing_df = df.isnull().sum().reset_index()
            missing_df.columns = ["Column", "Missing Count"]
            missing_df = missing_df[missing_df["Missing Count"] > 0].sort_values("Missing Count", ascending=True)
            
            fig_missing = px.bar(missing_df, y="Column", x="Missing Count", orientation='h', title="Missing Values per Column", color="Missing Count")
            st.plotly_chart(fig_missing, use_container_width=True)

        st.divider()
        
        # --- Correlation Matrix ---
        # --- Correlation Matrix ---
        st.subheader("Correlation Matrix")
        numeric_df = df.select_dtypes(include=['float64', 'int64'])
        if not numeric_df.empty and numeric_df.shape[1] > 1:
            corr = numeric_df.corr()
            fig_corr = px.imshow(corr, text_auto=True, aspect="auto", color_continuous_scale='RdBu_r', title="Correlation Heatmap")
            st.plotly_chart(fig_corr, use_container_width=True)
        else:
            st.info("Not enough numeric columns for correlation matrix.")

        # --- Outlier Analysis ---
        st.divider()
        st.subheader("Outlier Detection (IQR Method)")
        
        if not numeric_cols.empty:
            outlier_col = st.selectbox("Select Column for Outliers", numeric_cols, key="dash_outlier_col")
            
            Q1 = df[outlier_col].quantile(0.25)
            Q3 = df[outlier_col].quantile(0.75)
            IQR = Q3 - Q1
            lower_bound = Q1 - 1.5 * IQR
            upper_bound = Q3 + 1.5 * IQR
            
            outliers = df[(df[outlier_col] < lower_bound) | (df[outlier_col] > upper_bound)]
            
            o1, o2 = st.columns([1, 2])
            with o1:
                st.metric("Outliers Found", outliers.shape[0], delta=f"{outliers.shape[0]/df.shape[0]*100:.1f}%")
                st.write(f"**Bounds:** [{lower_bound:.2f}, {upper_bound:.2f}]")
                
            with o2:
                fig_outlier_scatter = px.scatter(df, x=df.index, y=outlier_col, color=(df[outlier_col] < lower_bound) | (df[outlier_col] > upper_bound),
                                               color_discrete_map={True: "red", False: "blue"}, title="Outlier Visualization")
                st.plotly_chart(fig_outlier_scatter, use_container_width=True)
            
            if not outliers.empty:
                with st.expander("View Top Outliers"):
                    st.dataframe(outliers.sort_values(by=outlier_col, ascending=False).head(20), use_container_width=True)
        else:
            st.info("No numeric columns for outlier analysis.")

        # --- Multi-Dimensional Analysis ---
        st.divider()
        st.subheader("Multi-Dimensional Relationship Explorer")
        st.info("Explore relationships between up to 4 variables.")
        
        if len(numeric_cols) >= 2:
            md1, md2, md3, md4 = st.columns(4)
            x_dim = md1.selectbox("X-Axis", numeric_cols, index=0, key="md_x")
            y_dim = md2.selectbox("Y-Axis", numeric_cols, index=1 if len(numeric_cols) > 1 else 0, key="md_y")
            
            # Optional Size and Color
            size_dim = md3.selectbox("Size (Optional)", ["None"] + list(numeric_cols), key="md_size")
            color_dim = md4.selectbox("Color (Optional)", ["None"] + list(df.columns), key="md_color")
            
            plot_kwargs = {"x": x_dim, "y": y_dim, "title": f"Multivariate: {x_dim} vs {y_dim}"}
            if size_dim != "None":
                plot_kwargs["size"] = size_dim
            if color_dim != "None":
                plot_kwargs["color"] = color_dim
                
            fig_multi = px.scatter(df, **plot_kwargs)
            st.plotly_chart(fig_multi, use_container_width=True)
        else:
             st.info("Need at least 2 numeric columns for relationship explorer.")

        st.divider()

        # Export Logic (Moved here)
        from utils.pdf_exporter import generate_pdf_report, export_to_pptx
        from utils.pdf_helpers import format_chat_for_pdf

        st.subheader("Export Report")

        if "report_counter" not in st.session_state:
            st.session_state["report_counter"] = 0

        col1, col2 = st.columns(2)

        with col1:
            if st.button("Export PDF Report", key="pdf_export_tab5"):
                formatted_chat = format_chat_for_pdf(st.session_state.get("chat_history", []))
                
                insights_dict = st.session_state.get("insights", {})
                insights = list(insights_dict.values()) if isinstance(insights_dict, dict) else insights_dict

                session = {
                    "df": df,
                    "name": st.session_state.get("name", "Unnamed Dataset"),
                    "selected_insight_results": insights,
                    "chat_history": formatted_chat
                }

                output_path = generate_pdf_report(
                    session=session,
                    filename="final_analysis_report.pdf",
                    model_source="groq"  
                )

                with open(output_path, "rb") as f:
                    pdf_bytes = f.read()

                st.download_button(
                    label="Download PDF",
                    data=pdf_bytes,
                    file_name="final_analysis_report.pdf",
                    mime="application/pdf"
                )
                st.success("PDF exported successfully!")
                st.session_state["report_counter"] += 1
                st.balloons()
        