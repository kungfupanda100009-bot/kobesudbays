import base64
import json
import os
import time
import uuid
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def update_board(board, values, run_id):
    missions = board["missions"]
    action = values["MISSION_ACTION"]
    if action == "Publish a mission":
        title = values["MISSION_TITLE"].strip()
        details = values["MISSION_DETAILS"].strip()
        try:
            reward = int(values["MISSION_REWARD"])
        except ValueError:
            raise ValueError("Enter a whole number for the reward.") from None

        if not title or len(title.encode("utf-16-le")) > 200:
            raise ValueError("Enter a mission name of up to 100 characters.")
        if len(details.encode("utf-16-le")) > 700 or not 0 <= reward <= 999999:
            raise ValueError("Use at most 350 characters of details and a reward from 0 to 999999.")

        mission_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"kobe-mission:{run_id}"))
        if any(mission["id"] == mission_id for mission in missions):
            return None
        if len(missions) >= 200:
            raise ValueError("This board already has 200 missions.")

        missions.insert(0, {"id": mission_id, "title": title, "details": details,
                            "reward": reward, "done": False})
        return "Publish a mission"

    if action != "Approve completion":
        raise ValueError("Choose an action.")

    code = values["MISSION_CODE"].strip().lower()
    mission = next((entry for entry in missions if entry["id"] == code), None)
    if mission is None:
        raise ValueError("Copy the completion code from Kobe's request into the form.")
    if mission["done"]:
        return None
    mission["done"] = True
    return "Approve mission completion"


def main():
    url = f"{os.environ['GITHUB_API_URL']}/repos/{os.environ['GITHUB_REPOSITORY']}/contents/missions.json"
    headers = {"Accept": "application/vnd.github+json",
               "Authorization": f"Bearer {os.environ['GH_TOKEN']}",
               "Content-Type": "application/json"}

    for attempt in range(4):
        with urlopen(Request(f"{url}?ref=main", headers=headers), timeout=20) as response:
            file = json.load(response)
        board = json.loads(base64.b64decode(file["content"]))
        message = update_board(board, os.environ, os.environ["GITHUB_RUN_ID"])
        if message is None:
            print("This change was already saved.")
            return

        updated = json.dumps(board, ensure_ascii=False, indent=2) + "\n"
        payload = {"message": message, "branch": "main", "sha": file["sha"],
                   "content": base64.b64encode(updated.encode()).decode()}
        try:
            request = Request(url, data=json.dumps(payload).encode(), headers=headers, method="PUT")
            with urlopen(request, timeout=20):
                print(f"Saved: {message}")
                return
        except HTTPError as error:
            if error.code != 409 or attempt == 3:
                raise
            time.sleep(attempt + 1)


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        raise SystemExit(str(error)) from None
