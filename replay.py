
import json
import csv
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

results = []

with open("operations.jsonl", "r", encoding="utf-8") as file:
    for line in file:
        operation = json.loads(line)

        response = client.request(
            method=operation["method"],
            url=operation["path"],
            headers=operation.get("headers", {}),
            json=operation.get("body")
        )

        try:
            data = response.json()
        except ValueError:
            data = {}

        results.append({
            "step": operation["step"],
            "status": response.status_code,
            "error": data.get("error", "")
        })

        print(
            f'Step {operation["step"]}: '
            f'{response.status_code} '
            f'{data.get("error", "SUCCESS")}'
        )

with open("results.csv", "w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=["step", "status", "error"]
    )
    writer.writeheader()
    writer.writerows(results)

print("\nReplay completed!")
print(f"Total operations: {len(results)}")
print("Results saved to results.csv")
