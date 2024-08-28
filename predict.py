import joblib
from main import preprocess_text # Reuse the same preprocessing function

def predict_team(bug_title, bug_description):
    """
    Loads the trained model and predicts the assignee team for a new bug.
    """
    # Load the saved model pipeline
    try:
        model = joblib.load('models/bug_triage_model.joblib')
    except FileNotFoundError:
        return "Model not found. Please run main.py to train and save the model first."

    # Combine and preprocess the new bug report
    bug_text = bug_title + ' ' + bug_description
    clean_bug_text = preprocess_text(bug_text)

    # The model pipeline expects a list or iterable of texts
    prediction = model.predict([clean_bug_text])

    # The prediction is an array, so we get the first element
    return prediction[0]

if __name__ == "__main__":
    # --- Example of a new bug report ---
    new_bug_title = "Audit log query missing index"
    new_bug_description = "Audit log queries take 30 seconds because the composite index on (tenant_id, created_at) is missing."

    # Get the prediction
    predicted_team = predict_team(new_bug_title, new_bug_description)

    print("--- New Bug Report ---")
    print(f"Title: {new_bug_title}")
    print(f"Description: {new_bug_description}")
    print("------------------------")
    print(f"✅ Predicted Assignee Team: {predicted_team}")
    