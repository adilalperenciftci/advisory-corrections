from collections import Counter
from math import sqrt
from statistics import NormalDist


def wilson(correct, total):
    if total == 0:
        return [0, 1]
    z = NormalDist().inv_cdf(0.975)
    share = correct / total
    base = 1 + z * z / total
    center = (share + z * z / (2 * total)) / base
    spread = z * sqrt(share * (1 - share) / total + z * z / (4 * total * total)) / base
    return [center - spread, center + spread]


def summarize_calibration(rows):
    by_answer = {
        "affected": Counter(),
        "safe": Counter(),
    }
    wrong = []
    eligible = 0
    no_answer = 0
    for row in rows:
        if len(row) == 3:
            continue
        if len(row) != 4:
            raise ValueError(f"unexpected calibration row: {row}")
        eligible += 1
        advisory_id, package, last_affected, first_fixed = row
        for release, expected, answer in (
            ("last_affected", "affected", last_affected),
            ("first_fixed", "safe", first_fixed),
        ):
            if answer is None:
                no_answer += 1
                continue
            if answer not in by_answer:
                raise ValueError(f"unexpected code answer: {answer}")
            by_answer[answer]["answers"] += 1
            if answer == expected:
                by_answer[answer]["correct"] += 1
            else:
                wrong.append(
                    {
                        "id": advisory_id,
                        "package": package,
                        "release": release,
                        "expected": expected,
                        "answer": answer,
                    }
                )
    answers = sum(value["answers"] for value in by_answer.values())
    correct = sum(value["correct"] for value in by_answer.values())
    summary = {
        label: {
            "answers": value["answers"],
            "correct": value["correct"],
            "accuracy": value["correct"] / value["answers"] if value["answers"] else 0,
            "ci95": wilson(value["correct"], value["answers"]),
        }
        for label, value in by_answer.items()
    }
    return {
        "advisories": len(rows),
        "packages": len({row[1] for row in rows}),
        "eligible_advisories": eligible,
        "answer_opportunities": eligible * 2,
        "no_answer": no_answer,
        "no_answer_share": no_answer / (eligible * 2) if eligible else 0,
        "answers": answers,
        "correct": correct,
        "accuracy": correct / answers if answers else 0,
        "ci95": wilson(correct, answers),
        "by_answer": summary,
        "usable_at_90_percent": all(
            value["answers"] and value["correct"] / value["answers"] >= 0.9
            for value in by_answer.values()
        ),
        "wrong": wrong,
    }
