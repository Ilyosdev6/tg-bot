def evaluate_answers(user_answers: list, correct_answers: list):
    def normalize(ans: str) -> str:
        return ans.strip().lower().replace(".", "").lstrip("0")

    total = len(correct_answers)
    correct = 0
    comparison = []

    for i, answer in enumerate(user_answers):
        expected = correct_answers[i] if i < total else ""
        if normalize(answer) == normalize(expected):
            correct += 1
        comparison.append((answer, expected))

    accuracy = (correct / total) * 100 if total else 0.0
    score = (correct / total) * 50 if total else 0.0

    return {
        "correct_count": correct,
        "accuracy": accuracy,
        "score": score,
        "comparison": comparison,
    }

def get_rank(score: float) -> str:
    if score >= 700:
        return "Master"
    elif score >= 500:
        return "Champion"
    elif score >= 350:
        return "Expert"
    elif score >= 200:
        return "Skilled"
    elif score >= 100:
        return "Learner"
    else:
        return "Novice"

