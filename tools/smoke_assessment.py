"""Submits one Community Room design to a running server and prints each event as it arrives.

    python tools/smoke_assessment.py [http://localhost:8000]

It makes about 8 real AI calls. The design has known flaws: R3 misreads its quote, D3 is far too big
for 30 bookings a week, R5 quotes nothing, and no decision explains the printer.
"""

import json
import sys
import time

import httpx2

FENCE = "```"
CALENDAR = 'Calendar[("Shared calendar [datastore]")]'


def decision(number, title, because, instead_of, trade_off, sketch):
    return (
        f"- **D{number}** {title}\n  - Because: {because}\n  - Instead of: {instead_of}\n  - Trade-off: {trade_off}\n"
        f"  {FENCE}mermaid\n  flowchart TD\n    {sketch}\n  {FENCE}\n"
    )


DOCUMENT = (
    "## Requirements\n"
    '- **R1** Two groups must never hold the same room at once — [Problem](#cs "both arrived at 10am on Saturday")\n'
    '- **R2** Every phone booking must reach the record — [Problem](#cs "Some notes never make it into the book.")\n'
    '- **R3** Every booker must be given a smartphone — [Problem](#cs "some of them don\'t have smartphones")\n'
    '- **R4** It must cope with about 30 bookings a week — [Problem](#cs "about 30 bookings a week")\n'
    "- **R5** It must look modern\n\n## Decisions\n"
    + decision(1, "Staff type each booking into one shared calendar during the call", "[R2](#R2)", "writing notes first", "calls take longer", f'Staff["Staff [person]"] --> {CALENDAR}')
    + decision(2, "The calendar refuses a room and time already taken", "[R1](#R1)", "staff check by eye", "staff must offer another slot", CALENDAR)
    + decision(3, "Host it on our own Kubernetes cluster", "[R4](#R4)", "a hosted calendar", "more to run", f'K8s["Cluster [container]"] --> {CALENDAR}')
    + f'\n## Final diagram\n{FENCE}mermaid\nflowchart TD\n  Staff["Staff [person]"] --> {CALENDAR}\n'
    f'  Calendar --> Printer["Weekly printout"]\n{FENCE}\n'
)
ANSWERS = [
    {"scenarioId": "sc.clash", "decisionIds": ["D2"], "nodeIds": ["Calendar"], "explanation": "The calendar refuses the second booking and staff offer another slot."},
    {"scenarioId": "sc.no-smartphone", "decisionIds": ["D1"], "nodeIds": ["Calendar"], "explanation": "Staff save it while she is on the phone."},
]


def main() -> int:
    url = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
    started, name = time.perf_counter(), ""
    body = {"caseId": "community-room", "document": DOCUMENT, "answers": ANSWERS}
    with httpx2.stream("POST", f"{url}/api/assessments", json=body, timeout=httpx2.Timeout(30, read=60)) as response:
        if response.status_code != 200:
            print(response.status_code, response.read().decode())
            return 1
        for line in response.iter_lines():
            at = f"{time.perf_counter() - started:5.1f}s"
            if line.startswith(":"):
                print(at, "heartbeat", flush=True)
            elif line.startswith("event: "):
                name = line.removeprefix("event: ")
            elif line.startswith("data: "):
                data = json.loads(line.removeprefix("data: "))
                if name == "progress":
                    print(at, data["check"], data["status"], flush=True)
                elif name == "result":
                    print(at, "result from", ", ".join(data["models"]), "| failed checks:", data["failedChecks"] or "none")
                    print("  traceability", {each["id"]: each["state"] for each in data["traceability"]["keyPoints"]})
                    print("  rationale   ", {each["itemId"]: each["verdict"] for each in data["rationale"]})
                    print("  scenarios   ", {each["scenarioId"]: each["outcome"] for each in data["scenarios"]})
                    return 0
                else:
                    print(at, name, data)
    return 1


if __name__ == "__main__":
    sys.exit(main())
