# utils/ml_engine.py

import os
import joblib
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score, roc_auc_score,
    r2_score, mean_squared_error, mean_absolute_error,
    silhouette_score, davies_bouldin_score, calinski_harabasz_score
)

# Models
from sklearn.linear_model import LinearRegression, LogisticRegression, Lasso, Ridge
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.svm import SVC, SVR
from sklearn.neighbors import KNeighborsClassifier
from sklearn.naive_bayes import GaussianNB
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
from sklearn.cluster import KMeans, DBSCAN, AgglomerativeClustering
from sklearn.mixture import GaussianMixture
import xgboost as xgb


# -----------------------
# Problem Type Detection
# -----------------------
def detect_problem_type(df, target_col):
    """Auto-detect ML problem type based on target column dtype & unique values."""
    if target_col is None:
        return "Clustering"

    target = df[target_col]
    if pd.api.types.is_numeric_dtype(target):
        if target.nunique() < 15:
            return "Classification"
        else:
            return "Regression"
    else:
        return "Classification"


# -----------------------
# Model Training
# -----------------------
def train_models(df, target_col=None, problem_type=None,
                 auto="Auto", selected_features=None,
                 cv=True, tune=False, save_path="best_model.pkl",
                 session=None):
    """
    Train and evaluate models for Classification, Regression, or Clustering.
    Supports session persistence to avoid reset after download.
    """
    models, metrics = {}, {}
    best_model, best_params, predictions = None, None, None

    scaler = StandardScaler()
    encoders = {}

    # -----------------------
    # Feature selection
    # -----------------------
    if selected_features:
        X = df[selected_features]
    else:
        X = df.drop(columns=[target_col]) if target_col else df.copy()
    y = df[target_col] if target_col else None

    # Auto problem detection if not provided
    if problem_type is None or problem_type == "Auto":
        problem_type = detect_problem_type(df, target_col)

    # Encode categorical features
    X_processed = X.copy()
    for col in X_processed.select_dtypes(include=["object", "category"]).columns:
        le = LabelEncoder()
        X_processed[col] = le.fit_transform(X_processed[col].astype(str))
        encoders[col] = le

    X_scaled = scaler.fit_transform(X_processed)

    # -----------------------
    # Classification
    # -----------------------
    if problem_type == "Classification":
        model_candidates = {
            "LogisticRegression": LogisticRegression(max_iter=500),
            "DecisionTreeClassifier": DecisionTreeClassifier(),
            "RandomForestClassifier": RandomForestClassifier(),
            "XGBoostClassifier": xgb.XGBClassifier(use_label_encoder=False, eval_metric="logloss"),
            "SVC": SVC(probability=True),
            "KNN": KNeighborsClassifier(),
            "NaiveBayes": GaussianNB(),
        }

        X_train, X_test, y_train, y_test = train_test_split(X_scaled, y, test_size=0.2, random_state=42)
        if predictions is None:
            predictions = np.zeros(len(y))  # fallback dummy predictions


        for name, model in model_candidates.items():
            if tune:
                params = get_hyperparams(name, problem_type)
                gs = GridSearchCV(model, params, cv=3, scoring="accuracy")
                gs.fit(X_train, y_train)
                model = gs.best_estimator_
                best_params = gs.best_params_
            else:
                model.fit(X_train, y_train)

            y_pred = model.predict(X_test)
            models[name] = model

            try:
                metrics[name] = {
                    "Accuracy": accuracy_score(y_test, y_pred),
                    "Precision": precision_score(y_test, y_pred, average="weighted"),
                    "Recall": recall_score(y_test, y_pred, average="weighted"),
                    "F1": f1_score(y_test, y_pred, average="weighted"),
                    "ROC-AUC": roc_auc_score(pd.get_dummies(y_test),
                                             model.predict_proba(X_test),
                                             multi_class="ovr")
                }
            except:
                metrics[name] = {
                    "Accuracy": accuracy_score(y_test, y_pred),
                    "Precision": precision_score(y_test, y_pred, average="weighted"),
                    "Recall": recall_score(y_test, y_pred, average="weighted"),
                    "F1": f1_score(y_test, y_pred, average="weighted"),
                    "ROC-AUC": None
                }

            if best_model is None or metrics[name]["Accuracy"] > metrics[best_model]["Accuracy"]:
                best_model = name
                predictions = y_pred

    # -----------------------
    # Regression
    # -----------------------
    elif problem_type == "Regression":
        model_candidates = {
            "LinearRegression": LinearRegression(),
            "DecisionTreeRegressor": DecisionTreeRegressor(),
            "Ridge": Ridge(),
            "Lasso": Lasso(),
            "RandomForestRegressor": RandomForestRegressor(),
            "XGBoostRegressor": xgb.XGBRegressor(),
            "SVR": SVR()
        }

        X_train, X_test, y_train, y_test = train_test_split(X_scaled, y, test_size=0.2, random_state=42)

        for name, model in model_candidates.items():
            if tune:
                params = get_hyperparams(name, problem_type)
                gs = GridSearchCV(model, params, cv=3, scoring="r2")
                gs.fit(X_train, y_train)
                model = gs.best_estimator_
                best_params = gs.best_params_
            else:
                model.fit(X_train, y_train)

            y_pred = model.predict(X_test)
            models[name] = model

            metrics[name] = {
                "RMSE": np.sqrt(mean_squared_error(y_test, y_pred)),
                "MAE": mean_absolute_error(y_test, y_pred),
                "R2": r2_score(y_test, y_pred)
            }

            if best_model is None or metrics[name]["R2"] > metrics[best_model]["R2"]:
                best_model = name
                predictions = y_pred

    # -----------------------
    # Clustering
    # -----------------------
    elif problem_type == "Clustering":
        model_candidates = {
            "KMeans": KMeans(n_clusters=3, random_state=42),
            "DBSCAN": DBSCAN(),
            "Agglomerative": AgglomerativeClustering(n_clusters=3),
            "GaussianMixture": GaussianMixture(n_components=3, random_state=42),
        }

        for name, model in model_candidates.items():
            labels = model.fit_predict(X_scaled)
            models[name] = model
            try:
                metrics[name] = {
                    "Silhouette": silhouette_score(X_scaled, labels),
                    "DaviesBouldin": davies_bouldin_score(X_scaled, labels),
                    "CalinskiHarabasz": calinski_harabasz_score(X_scaled, labels),
                }
            except:
                metrics[name] = {"Silhouette": None, "DaviesBouldin": None, "CalinskiHarabasz": None}

            if best_model is None or (metrics[name]["Silhouette"] or -999) > (metrics[best_model]["Silhouette"] or -999):
                best_model = name
                predictions = labels

    # -----------------------
    # Save Model Bundle
    # -----------------------
    model_bundle_path = None
    if best_model:
        model_bundle_path = f"{best_model}_bundle.pkl"
        joblib.dump({"model": models[best_model], "scaler": scaler, "encoders": encoders}, model_bundle_path)

    # -----------------------
    # Persist to session
    # -----------------------
    if session is not None:
        session["ml_results"] = {
            "models": models,
            "metrics": metrics,
            "best_model": best_model,
            "best_params": best_params,
            "predictions": predictions,
            "problem_type": problem_type,
            "model_bundle_path": model_bundle_path
        }

    return models, metrics, best_model, best_params, predictions, model_bundle_path


# -----------------------
# Hyperparameter Grids
# -----------------------
def get_hyperparams(model_name, problem_type):
    """Define search space for hyperparameter tuning."""
    grids = {
        "RandomForestClassifier": {"n_estimators": [50, 100], "max_depth": [3, 5, None]},
        "XGBoostClassifier": {"n_estimators": [50, 100], "max_depth": [3, 5]},
        "SVC": {"C": [0.1, 1, 10], "kernel": ["linear", "rbf"]},
        "KNN": {"n_neighbors": [3, 5, 7]},
        "DecisionTreeClassifier": {"max_depth": [3, 5, None]},
        "Ridge": {"alpha": [0.1, 1.0, 10]},
        "Lasso": {"alpha": [0.1, 1.0, 10]},
        "RandomForestRegressor": {"n_estimators": [50, 100], "max_depth": [3, 5, None]},
        "XGBoostRegressor": {"n_estimators": [50, 100], "max_depth": [3, 5]},
        "SVR": {"C": [0.1, 1, 10], "kernel": ["linear", "rbf"]},
        "DecisionTreeRegressor": {"max_depth": [3, 5, None]}
    }
    return grids.get(model_name, {})


# -----------------------
# Predictions
# -----------------------
def predict_input(model_name_or_obj, user_input, model_bundle_path=None):
    """Predict outcome from user-provided input using saved model/scaler/encoders."""
    input_df = pd.DataFrame([user_input])

    if model_bundle_path:
        model_bundle = joblib.load(model_bundle_path)
        model = model_bundle["model"]   # already the trained model
        scaler = model_bundle.get("scaler", None)
        encoders = model_bundle.get("encoders", {})

        # Apply label encoding back if needed
        for col, encoder in encoders.items():
            if col in input_df:
                input_df[col] = encoder.transform(input_df[col].astype(str))

        # Scale if scaler exists
        if scaler:
            input_df = scaler.transform(input_df)

        return model.predict(input_df)[0]

    # If no path, assume model object directly
    return model_name_or_obj.predict(input_df)[0]

# -----------------------
# Visualizations
# -----------------------
def plot_actual_vs_predicted(y_true, y_pred, model_name, problem_type):
    """Plot Actual vs Predicted values with algorithm-specific visualizations."""
    fig, ax = plt.subplots(figsize=(6, 4))

    if problem_type == "Regression":
        if "LinearRegression" in model_name:
            sns.scatterplot(x=range(len(y_true)), y=y_true, label="Actual", ax=ax)
            ax.plot(range(len(y_pred)), y_pred, color="red", label="Predicted (Line)")
            ax.set_title("Linear Regression: Actual vs Predicted")
        else:
            sns.scatterplot(x=y_true, y=y_pred, ax=ax)
            ax.plot([y_true.min(), y_true.max()],
                    [y_true.min(), y_true.max()],
                    "r--", label="Perfect Prediction")
            ax.set_xlabel("Actual")
            ax.set_ylabel("Predicted")
            ax.set_title(f"{model_name}: Actual vs Predicted")
            ax.legend()

    elif problem_type == "Classification":
        cm = pd.crosstab(y_true, y_pred)
        sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", ax=ax)
        ax.set_xlabel("Predicted")
        ax.set_ylabel("Actual")
        ax.set_title(f"{model_name}: Confusion Matrix")

    elif problem_type == "Clustering":
        ax.scatter(range(len(y_true)), y_true, c="blue", label="Cluster Assignments")
        ax.scatter(range(len(y_pred)), y_pred, c="red", alpha=0.5, label="Predicted Labels")
        ax.set_title(f"{model_name}: Cluster Assignments")
        ax.legend()

    return fig


def plot_clusters(X, labels):
    """Simple 2D visualization for clustering (first 2 features)."""
    fig, ax = plt.subplots(figsize=(6, 4))
    sns.scatterplot(x=X[:, 0], y=X[:, 1], hue=labels, palette="Set2", ax=ax)
    ax.set_title("Cluster Visualization")
    return fig
