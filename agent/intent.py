"""
intent.py — Classical intent classifier (TF-IDF + Logistic Regression).

Label: Intent classifier, NOT a language model.
Why this file exists:
Provides a lightweight, deterministic mapping from plain-text phrases to structured Skill classes
without requiring an LLM or GPU. Uses scikit-learn's TfidfVectorizer and LogisticRegression.
"""

import csv
from pathlib import Path
from typing import Dict, Optional, Tuple

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline


class ClassicalIntentClassifier:
    """TF-IDF + Logistic Regression Intent Classifier (Not an LLM)."""

    def __init__(self, data_csv_path: Optional[str] = None):
        if data_csv_path is None:
            data_csv_path = str(Path(__file__).resolve().parent.parent / "evals" / "intent_data.csv")
        self.data_csv_path = Path(data_csv_path)
        self.pipeline: Optional[Pipeline] = None
        self.test_accuracy: float = 0.0

    def train_and_evaluate(self) -> float:
        """Trains on 80% split and evaluates accuracy on 20% held-out test split."""
        phrases = []
        labels = []

        with open(self.data_csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for r in reader:
                phrases.append(r["phrase"])
                labels.append(r["skill_name"])

        if len(phrases) < 5:
            return 0.0

        X_train, X_test, y_train, y_test = train_test_split(
            phrases, labels, test_size=0.25, random_state=42
        )

        self.pipeline = Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True)),
            ("clf", LogisticRegression(C=10.0, random_state=42)),
        ])

        self.pipeline.fit(X_train, y_train)
        score = self.pipeline.score(X_test, y_test)
        self.test_accuracy = round(score * 100.0, 2)
        return self.test_accuracy

    def predict_skill(self, text: str) -> Tuple[str, float]:
        """Predicts the target skill name and confidence probability."""
        if self.pipeline is None:
            self.train_and_evaluate()

        assert self.pipeline is not None
        pred_label = self.pipeline.predict([text])[0]
        probs = self.pipeline.predict_proba([text])[0]
        max_prob = float(max(probs))
        return pred_label, round(max_prob, 3)
