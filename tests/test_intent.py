"""
test_intent.py — Unit tests for the scikit-learn TF-IDF + Logistic Regression intent classifier.
"""

from agent.intent import ClassicalIntentClassifier


def test_intent_classifier_accuracy_and_prediction():
    clf = ClassicalIntentClassifier()
    accuracy = clf.train_and_evaluate()
    # Accuracy on held-out split should be solid (>70%) on synthetic phrases
    assert accuracy >= 70.0

    # Test predictions
    pred, conf = clf.predict_skill("please create notes.txt and write buy milk")
    assert pred == "open_and_type"
    assert conf > 0.3

    pred_f, conf_f = clf.predict_skill("move a.txt into the reports directory")
    assert pred_f == "move_file"
    assert conf_f > 0.3

