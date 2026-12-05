"""Read-only Rinkhals ACE Pro status from a sanitized Kobra S1 response."""

import copy
import json
from pathlib import Path

from backend.app.services.printer_providers.moonraker import MoonrakerPrinterClient

ACE_STATUS = json.loads((Path(__file__).parent / "fixtures" / "rinkhals_ace_pro_status.json").read_text())
BASE_STATUS = {
    "print_stats": {"state": "standby", "filename": ""},
    "virtual_sdcard": {"progress": 0.0},
    "display_status": {"progress": 0.0},
    "extruder": {"temperature": 25.0, "target": 0.0},
    "heater_bed": {"temperature": 25.0, "target": 0.0},
}


def _client(monkeypatch, ace_status=ACE_STATUS, available=("ota_filament_hub",)):
    client = MoonrakerPrinterClient("http://printer.test", printer_model="Anycubic Kobra S1")
    queries = []

    def query_objects(names):
        queries.append(list(names))
        if names == ["mmu", "mmu_machine"]:
            return copy.deepcopy(ace_status)
        return copy.deepcopy(BASE_STATUS)

    monkeypatch.setattr(client, "_query_objects", query_objects)
    monkeypatch.setattr(client, "_available_objects", lambda: list(available))
    monkeypatch.setattr(client, "_query_fan_status", lambda *args: {})
    monkeypatch.setattr(client, "_query_chamber_status", lambda *args: {})
    assert client.request_status_update() is True
    return client, queries


def test_single_ace_unit_displays_occupied_and_empty_slots(monkeypatch):
    client, _ = _client(monkeypatch)
    (unit,) = client.state.raw_data["ams"]
    assert unit["module_type"] == "rinkhals_ace"
    assert unit["name"] == "ACE 1"
    assert [tray["id"] for tray in unit["tray"]] == [0, 1, 2, 3]
    assert [tray["state"] for tray in unit["tray"]] == [11, 9, 11, 11]
    assert [tray["tray_type"] for tray in unit["tray"]] == ["PETG", "", "PETG", "PLA"]
    assert [tray["tray_color"] for tray in unit["tray"]] == ["#FFFFFF", None, "#F40031", "#9E9E9E"]


def test_active_gate_marks_only_occupied_tray(monkeypatch):
    sample = copy.deepcopy(ACE_STATUS)
    sample["mmu"]["gate"] = 2
    client, _ = _client(monkeypatch, sample)
    assert [tray["active"] for tray in client.state.raw_data["ams"][0]["tray"]] == [False, False, True, False]
    assert client.state.tray_now == 2

    sample["mmu"]["gate"] = 1
    client, _ = _client(monkeypatch, sample)
    assert client.state.tray_now == 255
    assert not any(tray["active"] for tray in client.state.raw_data["ams"][0]["tray"])


def test_other_moonraker_printers_do_not_query_ace(monkeypatch):
    client, queries = _client(monkeypatch, available=())
    assert ["mmu", "mmu_machine"] not in queries
    assert "ams" not in client.state.raw_data


def test_rinkhals_virtual_objects_are_queried_without_list_entries(monkeypatch):
    client, queries = _client(monkeypatch)
    assert ["mmu", "mmu_machine"] in queries
    assert client.state.raw_data["ams"][0]["module_type"] == "rinkhals_ace"


def test_incomplete_ace_status_does_not_show_stale_slots(monkeypatch):
    sample = copy.deepcopy(ACE_STATUS)
    sample["mmu"]["gate_status"] = [1, 0]
    client, _ = _client(monkeypatch, sample)
    assert "ams" not in client.state.raw_data


def test_unknown_occupancy_does_not_claim_empty_or_loaded(monkeypatch):
    sample = copy.deepcopy(ACE_STATUS)
    sample["mmu"]["gate_status"][1] = -1
    client, _ = _client(monkeypatch, sample)
    assert "ams" not in client.state.raw_data


def test_requested_ace_map_is_read_back_before_direct_start(monkeypatch):
    client, _ = _client(monkeypatch)
    live = copy.deepcopy(ACE_STATUS)
    posted = []
    monkeypatch.setattr(client, "_query_objects", lambda names: copy.deepcopy({**live, "print_stats": {"state": "standby"}}))

    def post(path, payload):
        posted.append((path, payload))
        if path == "printer/gcode/script":
            live["mmu"]["ttg_map"] = [2, 1, 0, 3]

    monkeypatch.setattr(client, "_post", post)
    assert client.start_print("known-good.gcode", ams_mapping=[2, -1, 0]) is True
    assert posted == [
        ("printer/gcode/script", {"script": "MMU_TTG_MAP MAP=2,1,0,3"}),
        ("printer/print/start", {"filename": "known-good.gcode"}),
    ]


def test_ace_queued_map_rechecks_occupancy_at_dispatch(monkeypatch):
    client, _ = _client(monkeypatch)
    live = copy.deepcopy(ACE_STATUS)
    live["mmu"]["gate_status"][2] = 0
    posted = []
    monkeypatch.setattr(client, "_query_objects", lambda names: copy.deepcopy({**live, "print_stats": {"state": "standby"}}))
    monkeypatch.setattr(client, "_post", lambda *args: posted.append(args))
    assert client.start_print("queued.gcode", ams_mapping=[2, -1, 0]) is False
    assert client.last_error == "ACE slot 3 selected for T0 is empty or unknown."
    assert posted == []


def test_ace_map_readback_mismatch_stops_start(monkeypatch):
    client, _ = _client(monkeypatch)
    posted = []
    monkeypatch.setattr(client, "_query_objects", lambda names: {**copy.deepcopy(ACE_STATUS), "print_stats": {"state": "standby"}})
    monkeypatch.setattr(client, "_post", lambda *args: posted.append(args))
    assert client.start_print("known-good.gcode", ams_mapping=[2, -1, 0]) is False
    assert client.last_error == "The ACE slot map or gate occupancy changed before print start."
    assert posted == [("printer/gcode/script", {"script": "MMU_TTG_MAP MAP=2,1,0,3"})]


def test_ace_gate_emptied_after_map_write_stops_start(monkeypatch):
    client, _ = _client(monkeypatch)
    live = copy.deepcopy(ACE_STATUS)
    posted = []
    monkeypatch.setattr(client, "_query_objects", lambda names: copy.deepcopy({**live, "print_stats": {"state": "standby"}}))

    def post(path, payload):
        posted.append((path, payload))
        if path == "printer/gcode/script":
            live["mmu"]["ttg_map"] = [2, 1, 0, 3]
            live["mmu"]["gate_status"][2] = 0

    monkeypatch.setattr(client, "_post", post)
    assert client.start_print("queued.gcode", ams_mapping=[2, -1, 0]) is False
    assert client.last_error == "The ACE slot map or gate occupancy changed before print start."
    assert len(posted) == 1


def test_ace_map_unsupported_topology_stops_start(monkeypatch):
    client, _ = _client(monkeypatch)
    live = copy.deepcopy(ACE_STATUS)
    live["mmu_machine"]["num_units"] = 2
    posted = []
    monkeypatch.setattr(client, "_query_objects", lambda names: {**copy.deepcopy(live), "print_stats": {"state": "standby"}})
    monkeypatch.setattr(client, "_post", lambda *args: posted.append(args))
    assert client.start_print("known-good.gcode", ams_mapping=[2, -1, 0]) is False
    assert "single connected Rinkhals ACE" in client.last_error
    assert posted == []


def test_ace_mapping_is_not_ignored_when_status_disappears(monkeypatch):
    client, _ = _client(monkeypatch)
    client.state.raw_data.pop("ams")
    posted = []
    monkeypatch.setattr(client, "_post", lambda *args: posted.append(args))
    assert client.start_print("queued.gcode", ams_mapping=[2, -1, 0]) is False
    assert "connected Rinkhals ACE" in client.last_error
    assert posted == []


def test_ace_map_rejects_error_print_state_before_and_after_write(monkeypatch):
    client, _ = _client(monkeypatch)
    live = copy.deepcopy(ACE_STATUS)
    posted = []
    printer_state = {"state": "error"}
    monkeypatch.setattr(
        client,
        "_query_objects",
        lambda names: copy.deepcopy({**live, "print_stats": printer_state}),
    )

    def post(path, payload):
        posted.append((path, payload))
        if path == "printer/gcode/script":
            live["mmu"]["ttg_map"] = [2, 1, 0, 3]
            printer_state["state"] = "error"

    monkeypatch.setattr(client, "_post", post)
    assert client.start_print("queued.gcode", ams_mapping=[2, -1, 0]) is False
    assert posted == []

    printer_state["state"] = "standby"
    assert client.start_print("queued.gcode", ams_mapping=[2, -1, 0]) is False
    assert len(posted) == 1
    assert posted[0][0] == "printer/gcode/script"


def test_ace_map_rejects_topology_changed_during_readback(monkeypatch):
    client, _ = _client(monkeypatch)
    live = copy.deepcopy(ACE_STATUS)
    posted = []
    monkeypatch.setattr(client, "_query_objects", lambda names: {**copy.deepcopy(live), "print_stats": {"state": "standby"}})

    def post(path, payload):
        posted.append((path, payload))
        live["mmu"]["ttg_map"] = [2, 1, 0, 3]
        live["mmu_machine"]["num_units"] = 2

    monkeypatch.setattr(client, "_post", post)
    assert client.start_print("queued.gcode", ams_mapping=[2, -1, 0]) is False
    assert len(posted) == 1


def test_ace_print_without_slot_selection_keeps_existing_start_path(monkeypatch):
    client, _ = _client(monkeypatch)
    posted = []
    monkeypatch.setattr(client, "_post", lambda *args: posted.append(args))

    assert client.start_print("known-good.gcode", ams_mapping=[-1, 255]) is True
    assert posted[-1] == ("printer/print/start", {"filename": "known-good.gcode"})
