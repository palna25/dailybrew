"""Record eval-15 routing with every LLM call replaced by a deterministic mock."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import brewbuddy


def mocked_llm(system, user):
    return "LLM_CALLED", 1, 1


def main():
    brewbuddy.call_llm = mocked_llm
    questions_path = Path("eval/questions.txt")
    output_path = Path("tests/snapshot_eval15.json")

    with questions_path.open(encoding="utf-8") as questions_file:
        questions = [line.strip() for line in questions_file if line.strip()]

    snapshot = []
    for question in questions:
        result, retrieved_ids = brewbuddy.answer(question)
        if (result["input_tokens"] == 0 and result["output_tokens"] == 0
                and retrieved_ids == ["kb-004", "kb-017"]):
            route = "local-order"
        elif (result["input_tokens"] == 0 and result["output_tokens"] == 0
                and not retrieved_ids):
            route = "local-lowscore"
        else:
            route = "llm"
        _, hinglish_detected, _ = brewbuddy.expand_hinglish_query(question)
        snapshot.append({
            "question": question,
            "route": route,
            "retrieved_kb_ids": retrieved_ids,
            "hinglish_detected": hinglish_detected,
        })

    with output_path.open("w", encoding="utf-8") as output_file:
        json.dump(snapshot, output_file, indent=2, ensure_ascii=False)
    print(f"wrote {len(snapshot)} routing records to {output_path}")


if __name__ == "__main__":
    main()
