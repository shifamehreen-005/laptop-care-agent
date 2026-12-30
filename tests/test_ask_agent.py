"""Ask an agent builds folders from the ask, without moving files."""

import ask_agent


def test_group_by_type_gives_every_extension_a_folder() -> None:
    plan = [
        {"name": "a.html", "folder": "", "destination": "Review", "label_key": "Review"},
        {"name": "b.css", "folder": "", "destination": "Review", "label_key": "Review"},
        {"name": "c.pdf", "folder": "", "destination": "Receipts", "label_key": "Receipts"},
        {"name": "copy.html", "folder": "", "destination": "_safe_to_remove"},
    ]
    files = [
        {"name": "a.html", "folder": "", "extension": ".html"},
        {"name": "b.css", "folder": "", "extension": ".css"},
        {"name": "c.pdf", "folder": "", "extension": ".pdf"},
        {"name": "copy.html", "folder": "", "extension": ".html"},
    ]
    labels, new, note = ask_agent.apply_ask(plan, files, "Group by file type")
    assert "extension" in note.casefold() or "type" in note.casefold()
    assert {label["name"] for label in labels} == {"HTML", "CSS", "PDFs"}
    assert [(row["name"], row["destination"]) for row in new] == [
        ("a.html", "HTML"),
        ("b.css", "CSS"),
        ("c.pdf", "PDFs"),
        ("copy.html", "_safe_to_remove"),
    ]


def test_pick_mode() -> None:
    assert ask_agent.pick_mode("Group by file type") == "type"
    assert ask_agent.pick_mode("Sort by what's inside") == "judge"
    assert ask_agent.pick_mode("semester wise folders") == "judge"
    assert ask_agent.pick_mode("organize this") == "judge"


def test_judge_uses_the_names_it_is_given() -> None:
    plan = [
        {"name": "a.html", "folder": "", "destination": "Review", "label_key": "Review"},
        {"name": "b.html", "folder": "", "destination": "Review", "label_key": "Review"},
    ]
    files = [
        {"name": "a.html", "folder": "", "extension": ".html", "preview_text": "css lab"},
        {"name": "b.html", "folder": "", "extension": ".html", "preview_text": "css lab"},
    ]
    labels, new, note = ask_agent.apply_ask(
        plan,
        files,
        "Sort by what's inside",
        name_for_file=lambda record: "Web Lab",
    )
    assert "qwen" in note
    assert {label["name"] for label in labels} == {"Web Lab"}
    assert new[0]["destination"] == "Web Lab"
    assert new[1]["destination"] == "Web Lab"


def test_a_missing_answer_keeps_the_scan_folder() -> None:
    plan = [
        {"name": "a.pdf", "folder": "", "destination": "Receipts", "label_key": "Receipts"},
    ]
    files = [{"name": "a.pdf", "folder": "", "extension": ".pdf"}]
    labels, new, _note = ask_agent.apply_ask(
        plan,
        files,
        "Sort by what's inside",
        name_for_file=lambda record: "",
    )
    assert new[0]["destination"] == "Receipts"
    assert {label["name"] for label in labels} == {"Receipts"}


if __name__ == "__main__":
    test_group_by_type_gives_every_extension_a_folder()
    test_pick_mode()
    test_judge_uses_the_names_it_is_given()
    test_a_missing_answer_keeps_the_scan_folder()
    print("ok")


def _fake_model(folders, choose):
    def ask_json(prompt, schema, **kwargs):
        if "folders" in schema["properties"]:
            return {"folders": folders}
        names = [line.split("File name: ")[1] for line in prompt.splitlines() if line.startswith("File name: ")]
        return {"choices": [choose(name) for name in names]}

    return ask_json


def _leftover_files():
    files = [
        {"name": "trip_to_japan.txt", "folder": "", "extension": ".txt", "preview_text": "flights and hotel in Tokyo"},
        {"name": "pasta.txt", "folder": "", "extension": ".txt", "preview_text": "boil the noodles, make the sauce"},
        {"name": "blob.txt", "folder": "", "extension": ".txt", "preview_text": "qqq zzz qqq zzz qqq zzz"},
    ]
    plan = [{"name": f["name"], "folder": "", "destination": "Other"} for f in files]
    return files, plan


def test_invented_folders_hold_their_own_files(monkeypatch):
    from ui import ask as screen

    answers = {"trip_to_japan.txt": "Travel", "pasta.txt": "Recipes", "blob.txt": "Not sure"}
    monkeypatch.setattr(screen, "free_for_ask", lambda: None)
    monkeypatch.setattr(screen, "ask_json", _fake_model(["Travel", "Recipes"], answers.get))
    files, plan = _leftover_files()
    named = screen.judge_names(files, plan, "Sort by what's inside")
    labels, new, _ = ask_agent.apply_ask(
        plan, files, "Sort by what's inside", name_for_file=lambda r: named[f"/{r['name']}"]
    )
    assert sorted(label["name"] for label in labels) == ["Recipes", "Travel"]
    assert {a["name"]: a["destination"] for a in new} == {
        "trip_to_japan.txt": "Travel",
        "pasta.txt": "Recipes",
        "blob.txt": "",
    }
    assert [a["name"] for a in new if a.get("leave")] == ["blob.txt"]


def test_no_invented_folders_changes_nothing(monkeypatch):
    from ui import ask as screen

    monkeypatch.setattr(screen, "free_for_ask", lambda: None)
    monkeypatch.setattr(screen, "ask_json", _fake_model([], lambda name: "Other"))
    files, plan = _leftover_files()
    assert screen.judge_names(files, plan, "Sort by what's inside") is None


def test_folders_the_rules_use_are_offered_and_vague_names_are_dropped(monkeypatch):
    from planner import action_id
    from ui import ask as screen

    offered = []

    def model(prompt, schema, **kwargs):
        if "folders" in schema["properties"]:
            return {"folders": ["Documents", "Other", "Notes", "Travel"]}
        offered.extend(schema["properties"]["choices"]["items"]["enum"])
        return {"choices": ["Receipts"]}

    monkeypatch.setattr(screen, "free_for_ask", lambda: None)
    monkeypatch.setattr(screen, "ask_json", model)
    files = [
        {"name": "uber_receipt.txt", "extension": ".txt", "preview_text": "Receipt for your ride"},
        {"name": "gym.txt", "extension": ".txt", "preview_text": "Your plan renews. We charged 39.00."},
    ]
    plan = [{"name": f["name"], "folder": "", "destination": "Review"} for f in files]
    named = screen.judge_names(files, plan, "Sort by what's inside")

    assert offered == ["Receipts", "Travel", "Not sure"]
    assert named[action_id(files[1])] == "Receipts"


def test_folder_names_run_together_get_a_space():
    from ui.labels import plain_folder

    assert plain_folder("PartyIdeas") == "Party Ideas"
    assert plain_folder("Travel") == "Travel"
