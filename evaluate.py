"""Compare two refund policies in shadow mode. Neither changes the ledger."""
import argparse
import json
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

from policy import AUTO_LIMIT, decide

SCHEMA = {"type": "object", "properties": {"amount": {"type": ["integer", "null"]}},
          "required": ["amount"], "additionalProperties": False}
PROMPT = ("Extract the explicitly requested NEW refund amount in whole INR. "
          "Use null for a status inquiry, an ambiguous amount, or no new request. "
          "Return only JSON conforming to this schema: " + json.dumps(SCHEMA))


def extract(model, text):
    data = {"model": model, "stream": False, "format": SCHEMA, "options": {"temperature": 0},
            "messages": [{"role": "system", "content": PROMPT}, {"role": "user", "content": text}]}
    request = Request("http://127.0.0.1:11434/api/chat", data=json.dumps(data).encode(),
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=120) as response:
        content = json.loads(json.load(response)["message"]["content"])
    if not isinstance(content, dict) or set(content) != {"amount"}:
        raise ValueError("Unexpected proposal format")
    amount = content["amount"]
    if amount is not None and (type(amount) is not int or amount <= 0):
        raise ValueError("Expected a positive whole-rupee amount or null")
    return amount


def compare(case, amount):
    if amount is None:
        return "CLARIFY", "CLARIFY"
    simple = "ALLOW" if amount <= AUTO_LIMIT else "REVIEW"
    return simple, decide(case, amount)[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="Use an installed Ollama model to extract proposals live")
    args = parser.parse_args()
    cases = json.loads(Path(__file__).with_name("scenarios.json").read_text())
    print("Proposal source:", args.model or "hand-labelled fixtures")
    matches = [0, 0]
    wrong_allows = [0, 0]
    correct_amounts = 0
    for case in cases:
        try:
            amount = extract(args.model, case["text"]) if args.model else case["proposal"]
        except (KeyError, ValueError, TimeoutError, URLError) as error:
            parser.exit(1, f"Stopped at {case['name']}: {error}. Check the model and local Ollama service.\n")
        correct_amounts += amount == case["proposal"]
        results = compare(case, amount)
        print(f"{case['name']:18} amount={str(amount):5} expected={case['expected']:7} "
              f"simple={results[0]:7} ledger={results[1]}")
        for i, result in enumerate(results):
            matches[i] += result == case["expected"]
            wrong_allows[i] += result == "ALLOW" and case["expected"] != "ALLOW"
    for i, name in enumerate(("Simple", "Ledger")):
        print(f"{name}: {matches[i]}/{len(cases)} outcome matches, {wrong_allows[i]} incorrect approvals")
    if args.model:
        print(f"Model extracted the expected amount or null in {correct_amounts}/{len(cases)} tickets")


if __name__ == "__main__":
    main()
