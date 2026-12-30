"""
research_windows/eval_calibration.py — Experiment A: Intent calibration & dual abstention ablation.

Compares (1) raw LogisticRegression, (2) temperature-scaled, and (3) temperature-scaled + margin gate
across 5 stratified seeds using clean phrases, char-level STT typos, and out-of-scope 'unknown' inputs.
Strictly uses a public synthetic fixture (never reads personal data/intent_dataset.jsonl).
"""

import csv
from pathlib import Path
import random
import sys
from typing import Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.windows_assistant import intent_model as im

FIXTURE_DATA: List[Tuple[str, str]] = [
    ("open notepad app", "open_notepad"),
    ("pull up my notes editor", "open_notepad"),
    ("i want to jot down a memo", "open_notepad"),
    ("launch plain text editor", "open_notepad"),
    ("start writing in notepad", "open_notepad"),
    ("give me a blank note", "open_notepad"),
    ("bring up windows notepad", "open_notepad"),
    ("need somewhere to type text", "open_notepad"),
    ("open windows calculator", "open_calculator"),
    ("pull up calc tool", "open_calculator"),
    ("i need to add numbers", "open_calculator"),
    ("launch arithmetic calculator", "open_calculator"),
    ("do quick math calculation", "open_calculator"),
    ("show calculator on screen", "open_calculator"),
    ("open desktop calc app", "open_calculator"),
    ("start numbers calculator", "open_calculator"),
    ("open file explorer", "open_explorer"),
    ("browse folders on pc", "open_explorer"),
    ("show windows directories", "open_explorer"),
    ("pull up folder browser", "open_explorer"),
    ("view files on drive", "open_explorer"),
    ("open documents browser", "open_explorer"),
    ("launch file viewer", "open_explorer"),
    ("check desktop folders", "open_explorer"),
    ("open command prompt", "open_cmd"),
    ("give me a dos shell", "open_cmd"),
    ("pull up terminal window", "open_cmd"),
    ("start windows console", "open_cmd"),
    ("launch command line shell", "open_cmd"),
    ("bring up dos prompt", "open_cmd"),
    ("need command shell window", "open_cmd"),
    ("open cmd console", "open_cmd"),
    ("check tomorrow weather", "unknown"),
    ("play music on spotify", "unknown"),
    ("book a train ticket", "unknown"),
    ("turn up speaker volume", "unknown"),
    ("restart windows laptop", "unknown"),
    ("connect to wifi network", "unknown"),
    ("open task manager", "unknown"),
    ("take a screenshot now", "unknown"),
]

TYPO_PROBES: List[Tuple[str, str]] = [
    ("open notpad app", "open_notepad"),
    ("launch calcultor", "open_calculator"),
    ("show file explrer", "open_explorer"),
    ("open comand prompt", "open_cmd"),
    ("check wether tomorrow", "unknown"),
    ("play musik spotify", "unknown"),
]


def _make_typo_dataset(base: List[Tuple[str, str]]) -> Tuple[List[str], List[str]]:
    return [t for t, _ in base], [y for _, y in base]


def run_calibration_experiment(out_csv: Path, *, seeds: Tuple[int, ...] = (7, 19, 42, 101, 2024), tau: float = 0.50, delta: float = 0.15) -> List[Dict[str, object]]:
    from sklearn.model_selection import train_test_split

    texts, labels = _make_typo_dataset(FIXTURE_DATA)
    configs = [
        ("raw_logreg", False, 0.0),
        ("temp_scaled", True, 0.0),
        ("temp_scaled_margin", True, delta),
    ]
    acc_stats: Dict[str, Dict[str, List[float]]] = {
        name: {k: [] for k in ("acc", "ece", "brier", "oos_rec", "far", "cov", "temp")}
        for name, _, _ in configs
    }

    for seed in seeds:
        X_tr, X_te, y_tr, y_te = train_test_split(texts, labels, test_size=0.50, random_state=seed, stratify=labels)
        X_cal, X_eval, y_cal, y_eval = train_test_split(X_te, y_te, test_size=0.50, random_state=seed, stratify=y_te)
        # Append deterministic typo probes to final evaluation set.
        X_eval_full = list(X_eval) + [t for t, _ in TYPO_PROBES]
        y_eval_full = list(y_eval) + [y for _, y in TYPO_PROBES]

        pipe = im._build_pipeline()
        pipe.fit(X_tr, y_tr)
        classes = [str(c) for c in pipe.named_steps["clf"].classes_.tolist()]
        c2i = {c: i for i, c in enumerate(classes)}

        cal_logits = [[float(v) for v in row] for row in pipe.decision_function(X_cal).tolist()]
        eval_logits = [[float(v) for v in row] for row in pipe.decision_function(X_eval_full).tolist()]
        cal_y = [c2i[y] for y in y_cal]
        eval_y = [c2i[y] for y in y_eval_full]
        temp_opt = im.fit_temperature_scaling(cal_logits, cal_y)

        for name, use_temp, margin_gate in configs:
            t_use = temp_opt if use_temp else 1.0
            probs = [im._softmax_logits(row, temperature=t_use) for row in eval_logits]
            correct = 0
            oos_total = 0
            oos_caught = 0
            false_accept = 0
            accepted = 0
            for pr, y_true in zip(probs, y_eval_full):
                ranked = sorted(range(len(pr)), key=lambda i: pr[i], reverse=True)
                pred_lbl = classes[ranked[0]]
                top1 = pr[ranked[0]]
                margin = top1 - (pr[ranked[1]] if len(ranked) > 1 else 0.0)
                if pred_lbl == y_true:
                    correct += 1
                is_oos = (y_true == "unknown")
                accept = (pred_lbl != "unknown") and (top1 >= tau) and (margin >= margin_gate)
                if accept:
                    accepted += 1
                if is_oos:
                    oos_total += 1
                    if not accept:
                        oos_caught += 1
                    else:
                        false_accept += 1

            n = max(1, len(y_eval_full))
            acc_stats[name]["acc"].append(correct / n)
            acc_stats[name]["ece"].append(im.expected_calibration_error(probs, eval_y, n_bins=10))
            acc_stats[name]["brier"].append(im.brier_score(probs, eval_y))
            acc_stats[name]["oos_rec"].append(oos_caught / max(1, oos_total))
            acc_stats[name]["far"].append(false_accept / max(1, oos_total))
            acc_stats[name]["cov"].append(accepted / n)
            acc_stats[name]["temp"].append(t_use)

    rows: List[Dict[str, object]] = []
    for name, _, _ in configs:
        st = acc_stats[name]
        rows.append({
            "config": name,
            "seeds": len(seeds),
            "accuracy": round(sum(st["acc"]) / len(seeds), 4),
            "ece_10bin": round(sum(st["ece"]) / len(seeds), 4),
            "brier": round(sum(st["brier"]) / len(seeds), 4),
            "oos_recall": round(sum(st["oos_rec"]) / len(seeds), 4),
            "false_accept_rate": round(sum(st["far"]) / len(seeds), 4),
            "coverage": round(sum(st["cov"]) / len(seeds), 4),
            "mean_temp": round(sum(st["temp"]) / len(seeds), 4),
        })

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return rows


if __name__ == "__main__":
    dest = REPO_ROOT / "results_windows" / "calibration_metrics.csv"
    for r in run_calibration_experiment(dest):
        print(r)
