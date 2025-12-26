
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LogisticRegression, LinearRegression
from sklearn.metrics import accuracy_score, mean_squared_error, r2_score, classification_report
from sklearn.preprocessing import LabelEncoder
from sklearn.impute import SimpleImputer
import shap
import joblib
import os
import matplotlib.pyplot as plt

def preprocess_data(df, target_col):
    """
    Basic preprocessing: logical imputation and encoding.
    """
    df_processed = df.copy()
    
    # Drop columns with too many missing values
    threshold = 0.5
    df_processed = df_processed.loc[:, df_processed.isnull().mean() < threshold]
    
    # Impute missing values
    num_cols = df_processed.select_dtypes(include=[np.number]).columns
    cat_cols = df_processed.select_dtypes(include=['object']).columns
    
    imputer_num = SimpleImputer(strategy='mean')
    df_processed[num_cols] = imputer_num.fit_transform(df_processed[num_cols])
    
    imputer_cat = SimpleImputer(strategy='most_frequent')
    df_processed[cat_cols] = imputer_cat.fit_transform(df_processed[cat_cols])
    
    # Encode categorical variables
    label_encoders = {}
    for col in cat_cols:
        le = LabelEncoder()
        df_processed[col] = le.fit_transform(df_processed[col].astype(str))
        label_encoders[col] = le
        
    return df_processed, label_encoders

def run_ml(df, target_col, problem_type="classification", model_name="Random Forest"):
    """
    Runs a simple ML pipeline.
    """
    try:
        # Preprocess
        df_processed, _ = preprocess_data(df, target_col)
        
        X = df_processed.drop(columns=[target_col])
        y = df_processed[target_col]
        
        # Split
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        
        # Select Model
        model = None
        if problem_type == "classification":
            if model_name == "Random Forest":
                model = RandomForestClassifier()
            elif model_name == "Logistic Regression":
                model = LogisticRegression(max_iter=1000)
        elif problem_type == "regression":
            if model_name == "Random Forest":
                model = RandomForestRegressor()
            elif model_name == "Linear Regression":
                model = LinearRegression()
                
        if not model:
            return {"error": "Invalid model selection."}
            
        # Train
        model.fit(X_train, y_train)
        
        # Evaluate
        y_pred = model.predict(X_test)
        metrics = {}
        
        if problem_type == "classification":
            metrics["accuracy"] = accuracy_score(y_test, y_pred)
            metrics["report"] = classification_report(y_test, y_pred, output_dict=True)
        else:
            metrics["mse"] = mean_squared_error(y_test, y_pred)
            metrics["r2"] = r2_score(y_test, y_pred)
            
        return {
            "model": model,
            "X_train": X_train,
            "X_test": X_test,
            "metrics": metrics,
            "feature_names": X.columns.tolist()
        }
        
    except Exception as e:
        return {"error": str(e)}

def explain_model(model, X_train, X_test):
    """
    Generates SHAP values for explanation.
    Uses shap.Explainer by default, checks for specific model attributes to guide selection, 
    and robustly falls back to model-agnostic methods.
    """
    try:
        # Verify model is fitted
        try:
            from sklearn.utils.validation import check_is_fitted
            check_is_fitted(model)
        except Exception as fit_error:
            print(f"Model not fitted: {fit_error}")
            return None, None

        # Background sample for reference
        background = shap.utils.sample(X_train, 100)
        
        try:
            # 1. Try to specifically use TreeExplainer if it looks like a tree model
            # This is often faster/better but prone to version mismatch errors
            if "RandomForest" in str(type(model)):
                 explainer = shap.TreeExplainer(model)
                 # TreeExplainer usually doesn't need background for sklearn, 
                 # but sometimes passing it helps resolve feature naming issues.
                 # Let's try without background first which is standard for TreeExplainer
                 
                 # Check if it's a regressor or classifier to avoid estimators_ error on wrong attribute access if internal logic differs
                 # Actually TreeExplainer handles both, but let's be explicit if needed.
                 # The previous error 'estimators_' suggests that the SHAP version might be trying to access it incorrectly for the Regressor.
                 # We will wrap the check more broadly.
                 shap_values = explainer.shap_values(X_test)
                 return explainer, shap_values
            
            # 2. General Explainer for others
            explainer = shap.Explainer(model, background)
            shap_values = explainer(X_test)
            return explainer, shap_values
            
        except Exception as e:
            # If ANY method above fails (including 'estimators_' attribute error), fallback to blackbox
            print(f"Standard SHAP explanation failed ({e}). Falling back to PermutationExplainer...")
            
            try:
                # Define prediction capability based on model type
                if hasattr(model, "predict_proba"):
                    # For classification, explain likelihood
                    explainer = shap.PermutationExplainer(model.predict_proba, background)
                else:
                    explainer = shap.PermutationExplainer(model.predict, background)
                    
                shap_values = explainer(X_test)
                return explainer, shap_values
            except Exception as e_perm:
                print(f"PermutationExplainer also failed: {e_perm}")
                return None, None

    except Exception as e:
        print(f"SHAP explanation failed totally: {e}")
        return None, None

def save_trained_model(model, filename="model.pkl"):
    os.makedirs("models", exist_ok=True)
    path = os.path.join("models", filename)
    joblib.dump(model, path)
    return path
