# baseline.py: the naive version. Sends the WHOLE knowledge base every time.
import argparse
import glob, time, json
from llm import call_llm  # provider plugged in via llm.py (Gemini)


def load_kb():
    text = ""
    for path in sorted(glob.glob("kb/*")):
        text += open(path, encoding="utf-8").read() + "\n"
    return text


SYSTEM_PROMPT = """You are Brew Buddy, the friendly assistant for Daily Brew
coffee.
Answer ONLY using the knowledge base below. If the answer is not in it, say you
are not sure and offer to connect the customer to the support team.
Never give medical advice.
KNOWLEDGE BASE:
{kb}
"""


def answer(question):
    start = time.perf_counter()
    kb = load_kb()
    text, tok_in, tok_out = call_llm(SYSTEM_PROMPT.format(kb=kb), question)
    return {"question": question, "answer": text,
            "input_tokens": tok_in, "output_tokens": tok_out,
            "latency_s": round(time.perf_counter() - start, 6)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, help="run only the first N questions")
    args = parser.parse_args()

    questions = [q.strip() for q in open("eval/questions.txt", encoding="utf-8") if q.strip()]
    if args.limit is not None:
        questions = questions[:args.limit]
    results = [answer(q) for q in questions]
    with open("results_baseline.json", "w", encoding="utf-8") as output_file:
        json.dump(results, output_file, indent=2, ensure_ascii=False)
    print("done:", len(results), "questions")
