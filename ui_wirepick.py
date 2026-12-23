# Blockliner: ui_wirepick.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Take a wire away by dragging its end off a node, or move it onto another node (Nodes layer).

A wire is derived from the code: "A calls B" is a call block inside A. So taking the wire away means taking that call
out of A, and moving it means taking it out and putting the same call into the new node. Each is one Undo step.

Press on the dot at the end of a wire, or on an input dot of the node the wire ends at, and drag: the wire is picked up,
a dashed line follows the pointer (red over empty canvas: letting go removes the call). Let go over empty canvas to
remove the call, over another function node to move it there, over either of the two nodes it already joins to leave it
as it is. A press that does not move is a click, as before: it selects the wire, or opens the colour menu of the dot."""

import copy

from nodes_model import find_node_by_id

PICK_PX = 5  # a press that moves less than this is a click
DETACH, MOVE, KEEP = "#e06c75", "#e8a33d", "#888888"  # the dashed line: remove / move to the node below / leave


class WirePickMixin:
    _wire_pick = None  # while a wire is pressed or carried: see wire_pick_press

    # ---- what there is to pick up -------------------------------------------------------------------------------
    def incoming_call_source(self, target_id):
        """The node whose call wire ends at target_id (the last one in the list if several), or None."""
        shown = self.get_current_node_list(self.tabs[self.active_tab_index])
        if target_id not in {n["id"] for n in shown} or not self._wireable(target_id):
            return None
        found = None
        for node in shown:
            if node.get("kind", "function") == "function" and self._wireable(node["id"]) and target_id in node.get("references", []):
                found = node["id"]
        return found

    def _calls_removable(self, source, target):
        """True when source has a call block to target that can be taken out (not one inside another block's value)."""
        return bool(self.remove_first_func_call_targeting(copy.deepcopy(source["blocks"]), target["name"]))

    def _remove_calls(self, source, target):
        """Take every call block to target out of source; how many there were."""
        count = 0
        while count < 1000 and self.remove_first_func_call_targeting(source["blocks"], target["name"]):
            count += 1
        return count

    def _say_not_removable(self, source, target):
        self.bell()
        self.show_change_bar(
            f"\u2018{source['name']}\u2019 calls \u2018{target['name']}\u2019 from inside another block "
            f"(for example \u201cx = {target['name']}()\u201d). Open \u2018{source['name']}\u2019 and take that block out there.",
            undo=False,
        )

    # ---- pick up / carry / drop -----------------------------------------------------------------------------------
    def wire_pick_press(self, e, source_id, target_id, click=None):
        """Mouse pressed on the end of the wire source -> target. `click` runs if the press never turns into a drag."""
        self._wire_pick = {
            "source": source_id,
            "target": target_id,
            "xy": (e.x_root, e.y_root),
            "active": False,
            "temp": None,
            "hover": None,
            "click": click,
        }

    def _wire_pick_start(self, pick):
        """The press became a drag: hide the wire and draw the dashed line from its source instead."""
        tab = self.tabs[self.active_tab_index]
        src = find_node_by_id(tab["nodes"], pick["source"])
        pair = self._fileview_boxes.get(pick["source"])
        if src is None or pair is None:
            return False
        z = self.canvas_zoom
        x0 = src["canvas_x"] * z + (pair[1].winfo_width() or 220)
        y0 = src["canvas_y"] * z + (pair[1].winfo_height() or 70) / 2
        c = self.workspace_canvas
        tag = f"wire_{pick['source']}_{pick['target']}"
        c.itemconfigure(tag, state="hidden")
        c.itemconfigure(tag + "_end", state="hidden")
        pick["from"] = (x0, y0)
        pick["temp"] = c.create_line(x0, y0, x0, y0, fill=KEEP, width=2, dash=(5, 3), tags=("wire_drag_temp",))
        pick["active"] = True
        c.configure(cursor="hand2")
        return True

    def _wire_pick_zone(self, pick, cx, cy):
        """What letting go at canvas point (cx, cy) would do: ("detach", None), ("move", node id) or ("keep", None)."""
        over = self._node_box_at(cx, cy, functions_only=False)
        if over is None:
            return "detach", None
        node = find_node_by_id(self.tabs[self.active_tab_index]["nodes"], over)
        if over not in (pick["source"], pick["target"]) and node is not None and node.get("kind", "function") == "function":
            return "move", over
        return "keep", None

    def _wire_pick_hover(self, pick, node_id):
        if pick["hover"] == node_id:
            return
        if pick["hover"] is not None:
            self._paint_node_selection(pick["hover"])
        pair = self._fileview_boxes.get(node_id) if node_id is not None else None
        if pair is not None:
            pair[1].configure(highlightbackground=MOVE)
        pick["hover"] = node_id

    def wire_pick_motion(self, e):
        pick = self._wire_pick
        if pick is None:
            return
        if not pick["active"]:
            if abs(e.x_root - pick["xy"][0]) <= PICK_PX and abs(e.y_root - pick["xy"][1]) <= PICK_PX:
                return
            if not self._wire_pick_start(pick):
                self._wire_pick = None
                return
        cx, cy = self._canvas_screen_from_event(e)
        c = self.workspace_canvas
        c.coords(pick["temp"], *pick["from"], cx, cy)
        zone, over = self._wire_pick_zone(pick, cx, cy)
        c.itemconfigure(pick["temp"], fill={"detach": DETACH, "move": MOVE}.get(zone, KEEP))
        self._wire_pick_hover(pick, over)

    def wire_pick_release(self, e):
        pick, self._wire_pick = self._wire_pick, None
        if pick is None:
            return
        if not pick["active"]:
            if pick["click"] is not None:
                pick["click"]()
            return
        c = self.workspace_canvas
        cx, cy = self._canvas_screen_from_event(e)
        zone, over = self._wire_pick_zone(pick, cx, cy)
        c.delete(pick["temp"])
        self._wire_pick_hover(pick, None)
        c.configure(cursor="")
        source, target = pick["source"], pick["target"]
        tag = f"wire_{source}_{target}"
        c.itemconfigure(tag, state="normal")  # the wire is back unless what follows redraws it
        c.itemconfigure(tag + "_end", state="normal")
        if zone == "detach":
            self.detach_wire(source, target)
        elif zone == "move":
            self.move_wire(source, target, over)

    # ---- the two changes ------------------------------------------------------------------------------------------
    def detach_wire(self, source_id, target_id):
        """Remove the call(s) that make the wire source -> target. One Undo step. False when nothing could be removed."""
        tab = self.tabs[self.active_tab_index]
        source = find_node_by_id(tab["nodes"], source_id)
        target = find_node_by_id(tab["nodes"], target_id)
        if source is None or target is None:
            return False
        if not self._calls_removable(source, target):
            self._say_not_removable(source, target)
            return False
        self.record_project_undo("Disconnect nodes")
        self._remove_calls(source, target)
        self._fileview_selected_wire = None
        self.mark_active_tab_dirty()
        self.refresh_workspace()
        self.show_change_bar(f"\u2018{source['name']}\u2019 no longer calls \u2018{target['name']}\u2019.")
        return True

    def move_wire(self, source_id, old_id, new_id):
        """Make source call new instead of old: the call is taken out and put into the new node. One Undo step."""
        tab = self.tabs[self.active_tab_index]
        source = find_node_by_id(tab["nodes"], source_id)
        old = find_node_by_id(tab["nodes"], old_id)
        new = find_node_by_id(tab["nodes"], new_id)
        if source is None or old is None or new is None or new is source or new is old:
            return False
        if not self._calls_removable(source, old):
            self._say_not_removable(source, old)
            return False
        self.record_project_undo("Move connection")
        self._remove_calls(source, old)
        joined = self.add_wire_by_drag(source_id, new_id, notify=False, record=False)  # also refreshes
        if not joined:
            self.mark_active_tab_dirty()
            self.refresh_workspace()
        self._fileview_selected_wire = None
        if joined:
            self.show_change_bar(f"\u2018{source['name']}\u2019 now calls \u2018{new['name']}\u2019 instead of \u2018{old['name']}\u2019.")
        else:
            self.show_change_bar(
                f"\u2018{source['name']}\u2019 no longer calls \u2018{old['name']}\u2019 (\u2018{new['name']}\u2019 could not take the call)."
            )
        return True
