# Blockliner: ui_canvasview.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Files/Nodes canvas: wheel zoom, coordinate grid, view anchoring."""

import time
import tkinter as tk
import tkinter.font as tkfont
from canvas_view import (
    ZOOM_FRAME_MS,
    ZOOM_SETTLE_MS,
    ease_zoom,
    zoom_feel,
    use_zoom_preview,
    anchor_view_origin,
    box_look,
    clamp_zoom,
    grid_step,
    grid_values,
    lod_auto,
    lod_mode,
    auto_compact_zoom,
    zoom_after_wheel,
    zoom_anchor_point,
    zoom_factor,
)
from nodes_model import find_node_by_id


def fast_destroy(widget):
    """Destroy a widget and everything in it with ONE Tcl call. The Tcl commands its bindings registered are deleted
    (nothing leaks) and the widget is taken out of its parent's children, which is all Tkinter's destroy() adds."""
    stack = [widget]
    while stack:
        w = stack.pop()
        for name in getattr(w, "_tclCommands", None) or ():
            try:
                w.tk.deletecommand(name)
            except tk.TclError:
                pass
        w._tclCommands = None
        stack.extend(w.children.values())
    master = widget.master
    if master is not None and master.children.get(widget._name) is widget:
        del master.children[widget._name]
    widget.tk.call("destroy", widget._w)


GRID_COLOR = "#262626"
GRID_MAJOR_COLOR = "#2f2f2f"
AXIS_COLOR = "#3b5b7a"
LABEL_COLOR = "#6b6b6b"


class CanvasViewMixin:
    canvas_zoom = 1.0
    _rendered_zoom = 1.0
    _zoom_job = None
    _zoom_anchor = None
    _grid_job = None
    _zoom_fonts = None
    _zoom_hooks = None
    _rendered_look = None

    # ---- scaling helpers used when building boxes ------------------------
    # Boxes are NOT rebuilt on zoom: their fonts are shared Font objects
    # (one per base size/style) that are resized in place, and every other
    # zoom-dependent size (header width/height, paddings) is registered as a
    # "zoom hook" that is re-run on zoom. Only a change of LOOK (full box <->
    # names-only/gray when crossing LOD_ZOOM) rebuilds the boxes.
    def _zi(self, n):
        return max(1, int(round(n * self.canvas_zoom)))

    def _zpad(self, v):
        return tuple(self._zi(x) if x else 0 for x in v) if isinstance(v, (tuple, list)) else (self._zi(v) if v else 0)

    def _zfont_size(self, size):
        return max(5, int(round(size * self.canvas_zoom)))

    def _zfont(self, size, *style):
        """Shared, zoom-following font for canvas boxes and group titles."""
        if self._zoom_fonts is None:
            self._zoom_fonts = {}
        key = (size,) + tuple(style)
        f = self._zoom_fonts.get(key)
        want = self._zfont_size(size)
        if f is None:
            f = tkfont.Font(
                self,
                family="Segoe UI",
                size=want,
                weight="bold" if "bold" in style else "normal",
                slant="italic" if "italic" in style else "roman",
            )
            self._zoom_fonts[key] = f
        elif int(f.cget("size")) != want:
            f.configure(size=want)
        return f

    def _zhook(self, widget, fn):
        """Run fn now and again after every zoom (while widget lives)."""
        fn()
        if self._zoom_hooks is None:
            self._zoom_hooks = []
        self._zoom_hooks.append((widget, fn))

    def _zpack(self, widget, **opts):
        """pack() whose padx/pady/ipadx/ipady follow the zoom."""
        scaled = {k: opts.pop(k) for k in ("padx", "pady", "ipadx", "ipady") if k in opts}
        widget.pack(**opts)
        if scaled:
            self._zhook(widget, lambda: widget.pack_configure(**{k: self._zpad(v) for k, v in scaled.items()}))

    def _zconf(self, widget, add=0, **sizes):
        """configure(width=..., height=...) that follows the zoom (+add px)."""
        self._zhook(widget, lambda: widget.configure(**{k: self._zi(v) + add for k, v in sizes.items()}))

    def _look_now(self):
        """ "full", "names" or "gray" for the current zoom and setting."""
        return self._look_at(self.canvas_zoom)

    def _look_at(self, zoom):
        settings = getattr(self, "settings", {})
        mode = lod_mode(settings)
        return box_look(zoom, mode, self._auto_limit() if mode != "details" and lod_auto(settings) else None)

    def _auto_limit(self):
        """The zoom below which full boxes would overlap (canvas_view.auto_compact_zoom), worked out from where the boxes
        are now; kept for a moment, since it is asked for once per box."""
        now = time.monotonic()
        cached = getattr(self, "_auto_limit_cache", None)
        key = (self.view_mode, self.active_tab_index)
        if cached and cached[0] == key and now - cached[1] < 1.0:
            return cached[2]
        files = self.view_mode == "files"
        heights = self.__dict__.get("_full_box_heights", {})
        rects = []
        if files:
            for i, tab in enumerate(self.tabs):
                rects.append((tab.get("canvas_x", 0), tab.get("canvas_y", 0), 190, heights.get(("files", i), 86)))
        else:
            for node in self.get_current_node_list(self.tabs[self.active_tab_index]):
                w, h = self._node_size(node["id"])
                rects.append((node.get("canvas_x", 0), node.get("canvas_y", 0), w, h or heights.get(("file", node["id"]), 94)))
        limit = auto_compact_zoom(rects, files)
        self._auto_limit_cache = (key, now, limit)
        return limit

    def _lod_compact(self):
        """True when boxes should be drawn as just a title strip (zoomed far out)."""
        return self._look_now() != "full"

    def _lod_gray(self):
        return self._look_now() == "gray"

    def _fix_compact_size(self, box, header, model_width):
        """Give a compact box an exact size (title strip only), so zoomed-out
        boxes scale with the zoom instead of ballooning around their text."""
        self._zconf(header, width=model_width, height=36)
        self._zconf(box, add=4, width=model_width, height=36)
        box.pack_propagate(False)

    def _begin_canvas_render(self):
        """Called by render_file_view/render_files_view before building."""
        self._zoom_hooks = []
        self._rendered_zoom = self.canvas_zoom
        self._rendered_look = self._look_now()

    def destroy_boxes(self, widgets):
        """Destroy old box widgets (after the current event). Tkinter's own destroy() walks the tree widget by widget
        in Python, one Tcl call each (about 25 per node box); this drops the Python-side bookkeeping of the whole tree
        and lets Tcl destroy it in one call, which is several times faster on a canvas with 100+ nodes."""
        pending = self.__dict__.setdefault("_boxes_to_destroy", [])
        pending.extend(widgets)

        def run():
            # Tk takes ~10 ms per node box to tear down. Doing 100 of them in one go freezes the window for a second
            # right after the new boxes are drawn, so work in slices of ~15 ms and let the window breathe between them.
            end = time.perf_counter() + 0.015
            while pending and time.perf_counter() < end:
                w = pending.pop()
                try:
                    if w.winfo_exists():
                        fast_destroy(w)
                except tk.TclError:
                    pass
            if pending:
                self.after(5, run)

        self.after_idle(run)

    def _canvas_box_widgets(self):
        out = [b for _w, b in (getattr(self, "_fileview_boxes", None) or {}).values()]
        out += [b for _w, b in (getattr(self, "_filesview_boxes", None) or {}).values()]
        out += [v[1] for v in (getattr(self, "_widget_boxes", None) or {}).values()]
        return out

    def canvas_layer_active(self):
        """True on the Files and Nodes layers' canvas (not their code views)."""
        vm = getattr(self, "view_mode", None)
        return (vm == "files" and not getattr(self, "files_view_code_mode", False)) or (
            vm == "file" and not getattr(self, "file_view_code_mode", False)
        )

    # ---- zoom ------------------------------------------------------------
    def canvas_wheel_zoom(self, step):
        """Mouse wheel on the canvas layers = zoom around the pointer.
        Returns False when the current layer isn't a zoomable canvas."""
        if not self.canvas_layer_active():
            return False
        c = self.workspace_canvas
        pointer = (self.winfo_pointerx() - c.winfo_rootx(), self.winfo_pointery() - c.winfo_rooty())
        sx, sy = zoom_anchor_point(getattr(self, "settings", {}), pointer, (c.winfo_width(), c.winfo_height()))
        self.zoom_step(step, sx, sy)
        return True

    def zoom_step(self, step, sx, sy):
        self._dismiss_popup()  # a menu left open (a port's colours, a right-click menu) must not stay while the boxes resize
        z0 = self.canvas_zoom
        z1 = zoom_after_wheel(z0, step, zoom_factor(getattr(self, "settings", {})))
        if z1 == z0:
            return
        c = self.workspace_canvas
        # The canvas is still laid out at the last applied zoom until the
        # pending resize runs, so the model point under the pointer is read
        # at that zoom. Several fast wheel steps collapse into ONE resize.
        gz = self.shown_canvas_zoom()
        mx, my = c.canvasx(sx) / gz, c.canvasy(sy) / gz
        self._zoom_anchor = (mx, my, sx, sy)
        self._note_zoom_origin()
        self.canvas_zoom = z1
        self._cancel_zoom_job()
        if zoom_feel(getattr(self, "settings", {})) == "smooth":
            return self._glide_zoom(mx, my, sx, sy)
        if self._zprev is not None or use_zoom_preview(getattr(self, "settings", {}), len(self._preview_sources())):
            # Many boxes: turning the wheel only moves cheap stand-in rectangles; the real boxes (text, buttons)
            # are resized once, when the wheel has been still for a moment. Resizing them on every notch cost
            # ~40 ms a notch at 150 nodes and made them breathe (fonts round off differently from positions).
            self.zoom_preview_update(mx, my, sx, sy, z1)
            self._note_zoom_origin()
            self._zoom_job = self.after(ZOOM_SETTLE_MS, self._settle_zoom)
        else:
            self._zoom_job = self.after_idle(self.apply_zoom)  # few boxes: resize them live, as before

    def _glide_zoom(self, mx, my, sx, sy):
        """Smooth zoom: show the canvas at an eased zoom each frame (stand-ins only), then put the real boxes back."""
        self._glide_anchor = (mx, my, sx, sy)
        if getattr(self, "_glide_job", None) is None:
            self._glide_view = self.shown_canvas_zoom()
            self._glide_job = self.after(0, self._glide_frame)

    def _glide_frame(self):
        self._glide_job = None
        if not self.canvas_layer_active():
            return
        target = self.canvas_zoom
        self._follow_view_moves()
        self._glide_view = view = ease_zoom(self._glide_view, target)
        self.zoom_preview_update(*self._glide_anchor, view)
        self._note_zoom_origin()
        if view != target:
            self._glide_job = self.after(ZOOM_FRAME_MS, self._glide_frame)
        else:
            self._zoom_job = self.after(ZOOM_SETTLE_MS, self._settle_zoom)  # still: now the real boxes

    def _settle_zoom(self):
        """Swap the flat shapes back for the real boxes, but not under a drag of the view: rebuilding them in the middle
        of one is where the view could still twitch. The shapes move with the drag, and the swap waits for the release."""
        if getattr(self, "_pan_active", False):
            self._zoom_job = self.after(ZOOM_SETTLE_MS, self._settle_zoom)
            return
        if self.zoom_preview_fit():  # the shapes take the real boxes' exact size first, so the swap does not jump
            self._zoom_job = None
            self.zoom_preview_morph(self.apply_zoom)
            return
        self.apply_zoom()

    def _cancel_zoom_job(self):
        morph = getattr(self, "_morph_job", None)
        if morph is not None:
            try:
                self.after_cancel(morph)
            except tk.TclError:
                pass
            self._morph_job = None
        job = getattr(self, "_glide_job", None)
        if job is not None:
            try:
                self.after_cancel(job)
            except tk.TclError:
                pass
            self._glide_job = None
        if self._zoom_job is not None:
            try:
                self.after_cancel(self._zoom_job)
            except tk.TclError:
                pass
            self._zoom_job = None

    def set_zoom(self, z):
        """Programmatic zoom (keeps the view's top-left model point)."""
        self._dismiss_popup()
        self.canvas_zoom = clamp_zoom(z)
        self._zoom_anchor = None
        self.apply_zoom()

    def apply_zoom(self):
        self._cancel_zoom_job()
        self._follow_view_moves()
        rebuild = self._zprev is not None and (self._look_now() != self._rendered_look or not self._canvas_box_widgets())
        self.zoom_preview_end(keep_shapes=rebuild)
        anchor, self._zoom_anchor = self._zoom_anchor, None
        if not self.canvas_layer_active():
            self.zoom_preview_clear()
            return
        c = self.workspace_canvas
        if anchor is None:
            rz = self._rendered_zoom or 1.0
            anchor = (c.canvasx(0) / rz, c.canvasy(0) / rz, 0, 0)
        # Scroll to the new view FIRST: the resize below forces one screen
        # update, and everything on screen must already be final by then -
        # otherwise a frame shows the box resized but not yet moved (the
        # "stutter" when zooming fast).
        mx, my, sx, sy = anchor
        z = self.canvas_zoom
        self._set_view_origin(anchor_view_origin(mx, sx, z), anchor_view_origin(my, sy, z))
        if self._look_now() != self._rendered_look or not self._canvas_box_widgets():
            self.rerender_canvas_layer()
            self.redraw_grid()
            self.zoom_preview_clear()  # the new boxes are drawn: only now do the stand-ins go
        else:
            self.rescale_canvas_layer()
            self.schedule_cull()

    def rescale_canvas_layer(self):
        """Resize the boxes that are already on the canvas to the current
        zoom - nothing is destroyed or rebuilt, so nothing flashes."""
        z = self.canvas_zoom
        for key, f in (self._zoom_fonts or {}).items():
            want = self._zfont_size(key[0])
            if int(f.cget("size")) != want:
                f.configure(size=want)
        alive = []
        for w, fn in self._zoom_hooks or []:
            try:
                if w.winfo_exists():
                    fn()
                    alive.append((w, fn))
            except tk.TclError:
                pass
        self._zoom_hooks = alive
        c = self.workspace_canvas
        if self.view_mode == "files":
            for idx, (win, _b) in self._filesview_boxes.items():
                if 0 <= idx < len(self.tabs):
                    t = self.tabs[idx]
                    c.coords(win, t["canvas_x"] * z, t["canvas_y"] * z)
        else:
            tab = self.tabs[self.active_tab_index]
            for nid, (win, _b) in self._fileview_boxes.items():
                n = find_node_by_id(tab["nodes"], nid)
                if n:
                    c.coords(win, n["canvas_x"] * z, n["canvas_y"] * z)
        self.place_widget_boxes()
        c.delete("group")
        self.draw_groups()
        # Wires need the boxes' real sizes, which only exist after the
        # update below. Until then, scale the old wires to about the right
        # place, so the one frame drawn in between already looks right.
        f = z / (self._rendered_zoom or z)
        c.scale("wire", 0, 0, f, f)
        self.redraw_grid()
        self.update_idletasks()  # widgets take their new sizes before wires use them
        if self.view_mode == "files":
            self.draw_file_wires()
        else:
            self.draw_wires()
        self._update_fileview_scrollregion()
        self._rendered_zoom = z

    def rerender_canvas_layer(self):
        """Rebuild the canvas boxes/wires (cheaper than refresh_workspace).
        The new boxes are built and drawn BEFORE the old ones are removed,
        so the switch does not flash an empty canvas."""
        c = self.workspace_canvas
        old = self._canvas_box_widgets()
        c.addtag_withtag("fileview_old", "fileview")
        c.dtag("fileview_old", "fileview")
        if self.view_mode == "files":
            self.render_files_view()
        else:
            self.render_file_view()
        self.update_idletasks()
        c.delete("fileview_old")
        for w in old:
            try:
                w.destroy()
            except tk.TclError:
                pass

    def _set_view_origin(self, tlx, tly):
        c = self.workspace_canvas
        dx, dy = tlx - c.canvasx(0), tly - c.canvasy(0)
        c.configure(confine=False)
        c.scan_mark(0, 0)
        c.scan_dragto(int(round(-dx)), int(round(-dy)), gain=1)
        if getattr(self, "_pan_active", False):
            # This used up the canvas's one drag reference point. A drag of the view that is still going on needs it
            # back at the mouse, or its next move is measured from the corner and throws the view far away.
            c.scan_mark(*self._pan_last)
        self._expand_scrollregion_to_view()

    def _note_zoom_origin(self):
        """Where the zoom last left the view (see _follow_view_moves)."""
        c = self.workspace_canvas
        self._zoom_origin = (c.canvasx(0), c.canvasy(0))

    def _follow_view_moves(self):
        """While a zoom is settling it holds a point under the pointer. If something else moved the view since (a drag,
        a scroll, the touchpad), that is what the user wants: hold the model point that is there now instead, or
        finishing the zoom would pull the view back."""
        anchor = getattr(self, "_zoom_anchor", None)
        was = getattr(self, "_zoom_origin", None)
        if anchor is None or was is None:
            return
        c = self.workspace_canvas
        if abs(c.canvasx(0) - was[0]) < 1.5 and abs(c.canvasy(0) - was[1]) < 1.5:
            return
        anchor = getattr(self, "_zoom_anchor", None)
        if anchor is None:
            return
        _mx, _my, sx, sy = anchor
        c, gz = self.workspace_canvas, self.shown_canvas_zoom()
        self._zoom_anchor = self._glide_anchor = (c.canvasx(sx) / gz, c.canvasy(sy) / gz, sx, sy)

    def _expand_scrollregion_to_view(self):
        c = self.workspace_canvas
        c.configure(confine=False)
        vx0, vy0 = c.canvasx(0), c.canvasy(0)
        vx1, vy1 = c.canvasx(c.winfo_width()), c.canvasy(c.winfo_height())
        try:
            sx0, sy0, sx1, sy1 = [float(v) for v in str(c.cget("scrollregion")).split()]
        except ValueError:
            sx0, sy0, sx1, sy1 = vx0, vy0, vx1, vy1
        c.configure(scrollregion=(min(sx0, vx0), min(sy0, vy0), max(sx1, vx1), max(sy1, vy1)))

    # ---- coordinate grid -------------------------------------------------
    def install_grid(self):
        c = self.workspace_canvas
        c.configure(xscrollcommand=lambda *a: self.schedule_grid())
        c.bind("<Configure>", lambda e: self.schedule_grid(), add="+")

    def schedule_grid(self):
        self.schedule_cull()
        if self._grid_job is None:
            self._grid_job = self.after_idle(self._run_grid_job)

    def _run_grid_job(self):
        self._grid_job = None
        try:
            self.redraw_grid()
        except tk.TclError:
            pass

    def redraw_grid(self):
        """Faint grid + brighter x/y axes through 0,0 behind the boxes; the
        numbers along the top/left edge are the 'show_coords' setting."""
        c = self.workspace_canvas
        if not self.canvas_layer_active() or not c.find_withtag("fileview"):
            c.delete("grid")
            self._grid_key = None
            return
        z = self.canvas_zoom
        w, h = c.winfo_width(), c.winfo_height()
        x0, y0 = c.canvasx(0), c.canvasy(0)
        key = (x0, y0, w, h, z, bool(self.settings.get("show_coords", False)))
        if key == getattr(self, "_grid_key", None) and c.find_withtag("grid"):
            return  # same view as the grid already drawn: nothing to do
        self._grid_key = key
        c.delete("grid")
        step = grid_step(z)
        xs = grid_values(x0 / z, (x0 + w) / z, step)
        ys = grid_values(y0 / z, (y0 + h) / z, step)
        major = step * 5
        show = bool(self.settings.get("show_coords", False))
        font = ("Segoe UI", 8)
        for m in xs:
            x = m * z
            col = AXIS_COLOR if m == 0 else (GRID_MAJOR_COLOR if m % major == 0 else GRID_COLOR)
            c.create_line(x, y0, x, y0 + h, fill=col, tags=("grid",))
            if show:
                c.create_text(x + 3, y0 + 2, text=str(int(m)), anchor="nw", fill=LABEL_COLOR, font=font, tags=("grid",))
        for m in ys:
            y = m * z
            col = AXIS_COLOR if m == 0 else (GRID_MAJOR_COLOR if m % major == 0 else GRID_COLOR)
            c.create_line(x0, y, x0 + w, y, fill=col, tags=("grid",))
            if show:
                c.create_text(x0 + 3, y + 2, text=str(int(m)), anchor="nw", fill=LABEL_COLOR, font=font, tags=("grid",))
        c.tag_lower("grid")

    # ---- hit-testing for panning ------------------------------------------
    def _pan_blocking_items(self, x, y):
        """Canvas items under the point that should stop a pan from starting
        (boxes, wires, ...). The grid and group backgrounds never do."""
        c = self.workspace_canvas
        out = []
        for i in c.find_overlapping(x - 2, y - 2, x + 2, y + 2):
            if i == getattr(self, "workspace_frame_window_id", None):
                continue
            tags = c.gettags(i)
            if "grid" in tags or "group_body" in tags:
                continue
            out.append(i)
        return out
