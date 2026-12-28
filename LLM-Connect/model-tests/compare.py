"""Compare installed Ollama models on one Java task and compile their outputs."""
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROMPT = """Write a single Java class named Library in Library.java. Output only the code.
Provide public methods addBook(String id), registerMember(String id),
boolean borrowBook(String memberId, String bookId), and
boolean returnBook(String memberId, String bookId).
Borrow only existing available books for existing members, with a limit of 3
per member. Return only books borrowed by that member. Invalid requests return
false. Duplicate IDs must not replace existing records. Keep all state in memory."""

HARNESS = """public class Check {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
        System.out.println("PASS " + label);
    }
    public static void main(String[] args) {
        Library l = new Library();
        l.registerMember("m"); l.registerMember("n");
        for (int i=1; i<=4; i++) l.addBook("b"+i);
        l.addBook("b1");
        check(!l.borrowBook("missing", "b1"), "unknown member");
        check(!l.borrowBook("m", "missing"), "unknown book");
        check(l.borrowBook("m", "b1"), "first borrow");
        check(!l.borrowBook("n", "b1"), "duplicate book stays unavailable");
        check(!l.returnBook("n", "b1"), "wrong owner rejected");
        check(l.borrowBook("m", "b2"), "second borrow");
        check(l.borrowBook("m", "b3"), "third borrow");
        check(!l.borrowBook("m", "b4"), "limit enforced");
        check(l.returnBook("m", "b1"), "return");
        check(!l.returnBook("m", "b1"), "repeat return rejected");
        check(l.borrowBook("n", "b1"), "borrow after return");
        check(l.borrowBook("m", "b4"), "capacity restored");
    }
}
"""

def run(model):
    folder = ROOT / model.replace(':', '-')
    folder.mkdir(exist_ok=True)
    payload = json.dumps({"model": model, "stream": False, "think": False,
        "keep_alive": 0, "messages": [{"role": "user", "content": PROMPT}],
        "options": {"temperature": 0.2, "num_ctx": 4096, "num_predict": 2048}}).encode()
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", data=payload,
                                 headers={"Content-Type": "application/json"})
    start = time.monotonic()
    with urllib.request.urlopen(req, timeout=900) as response:
        data = json.load(response)
    elapsed = time.monotonic() - start
    content = data["message"]["content"]
    fenced = re.search(r"```(?:java)?\s*\n(.*?)```", content, re.S)
    code = fenced.group(1) if fenced else content.strip()
    (folder / "response.txt").write_text(content, encoding="utf-8")
    (folder / "Library.java").write_text(code, encoding="utf-8")
    (folder / "Check.java").write_text(HARNESS, encoding="utf-8")
    result = {"model": model, "seconds": round(elapsed, 1), "tokens": data.get("eval_count"),
              "finish": data.get("done_reason")}
    (folder / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result), flush=True)

def evaluate(model):
    folder = ROOT / model.replace(':', '-')
    result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    compiled = subprocess.run(["javac", "Library.java", "Check.java"], cwd=folder, capture_output=True, text=True, timeout=30)
    result["compile_exit"] = compiled.returncode
    if compiled.returncode:
        result["compiler"] = compiled.stderr[:2500]
    else:
        test = subprocess.run(["java", "Check"], cwd=folder, capture_output=True, text=True, timeout=30)
        result.update(test_exit=test.returncode, passes=test.stdout.count("PASS "),
                      output=(test.stdout + test.stderr)[-2500:])
    (folder / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result), flush=True)

if __name__ == "__main__":
    for model in ["qwen3.5:4b", "qwen2.5-coder:7b"]:
        if "--evaluate" in sys.argv:
            evaluate(model)
        else:
            run(model)
