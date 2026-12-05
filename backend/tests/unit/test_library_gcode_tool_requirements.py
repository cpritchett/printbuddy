"""Raw G-code tool choices in the library print dialog."""

from backend.app.api.routes.library import extract_gcode_tool_requirements


def test_gcode_requirements_use_only_executed_tools(tmp_path):
    source = tmp_path / "two-colour.gcode"
    source.write_text(
        "; T3 is a comment\n"
        "T0\nG1 X1\nT2 ; change tool\n"
        "; filament_type = PLA;PETG;PLA;ABS\n"
        "; filament_colour = #FF0000;#00FF00;#0000FF;#FFFFFF\n"
    )

    assert extract_gcode_tool_requirements(source) == [
        {"slot_id": 1, "type": "PLA", "color": "#FF0000", "used_grams": 0, "used_meters": 0, "tray_info_idx": ""},
        {"slot_id": 3, "type": "PLA", "color": "#0000FF", "used_grams": 0, "used_meters": 0, "tray_info_idx": ""},
    ]


def test_gcode_tool_discovery_does_not_limit_other_printers_to_four_tools(tmp_path):
    source = tmp_path / "multi-tool.gcode"
    source.write_text("T0\nT5\nT255\n" + "M118 " + "x" * 9000 + "\nT6\n")
    assert [row["slot_id"] for row in extract_gcode_tool_requirements(source)] == [1, 6, 7]
