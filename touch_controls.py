import math
import sys
import pygame

IS_WEB = (sys.platform == "emscripten")


def _detect_touch_device():
	if IS_WEB:
		try:
			import platform
			win = platform.window
			if getattr(win.navigator, "maxTouchPoints", 0) > 0:
				return True
			ua = str(getattr(win.navigator, "userAgent", "")).lower()
			if any(k in ua for k in ("android", "iphone", "ipad", "ipod", "mobile", "tablet")):
				return True
		except Exception:
			pass
	return False


class TouchController:
	def __init__(self, width=1280, height=720):
		self.width = width
		self.height = height
		self.dev_mode = False
		self.active = _detect_touch_device()
		self.fingers = {}
		self.stick_finger = None
		self.stick_dx = 0.0
		self.stick_dy = 0.0
		self.prev_buttons = set()
		self._layout()

	def toggle_dev_mode(self):
		self.dev_mode = not self.dev_mode
		self.active = self.dev_mode or _detect_touch_device()
		if not self.active:
			self.fingers.clear()
			self.stick_finger = None
			self.stick_dx = 0.0
			self.stick_dy = 0.0
			self.prev_buttons.clear()
		return self.active

	def resize(self, width, height):
		self.width = max(320, width)
		self.height = max(240, height)
		self._layout()

	def _layout(self):
		w, h = self.width, self.height
		self.stick_cx = int(w * 0.12)
		self.stick_cy = int(h * 0.77)
		self.stick_r = max(52, int(min(w, h) * 0.10))

		r_main = max(34, int(min(w, h) * 0.058))
		r_sub = max(28, int(min(w, h) * 0.046))
		self.buttons = {
			"fire_gun": (int(w * 0.91), int(h * 0.79), r_main + 8, "GUN", "#00FF66"),
			"fire_missile": (int(w * 0.81), int(h * 0.84), r_main, "MSL", "#00FFFF"),
			"drop_bomb": (int(w * 0.72), int(h * 0.87), r_sub, "BOMB", "#FFA500"),
			"fire_special": (int(w * 0.89), int(h * 0.61), r_sub, "SPCL", "#FFD700"),
			"deploy_flares": (int(w * 0.79), int(h * 0.67), r_sub, "FLARE", "#FF6666"),
			"toggle_gear": (int(w * 0.69), int(h * 0.72), r_sub - 2, "GEAR", "#94A3B8"),
		}

		cx = w // 2
		self.toggle_rect = (18, 18, 185, 52)
		self.tab_rect = (cx - 210, 90, cx + 210, 118)
		self.launch_rect = (cx - 240, 524, cx + 240, 566)
		self.retry_rect = (cx - 210, h // 2 + 68, cx - 15, h // 2 + 114)
		self.hangar_rect = (cx + 15, h // 2 + 68, cx + 210, h // 2 + 114)

	def _in_rect(self, px, py, rect):
		return rect[0] <= px <= rect[2] and rect[1] <= py <= rect[3]

	def _norm_pos(self, event):
		if hasattr(event, "x") and hasattr(event, "y"):
			return event.x * self.width, event.y * self.height
		return event.pos

	def _pointer_down(self, fid, px, py, in_menu, mission, try_launch_cb, crashed, launch_cb, menu_cb):
		self.fingers[fid] = (px, py)
		if in_menu:
			self._handle_menu_tap(px, py, mission, try_launch_cb)
		elif crashed:
			if self._in_rect(px, py, self.retry_rect):
				launch_cb()
			elif self._in_rect(px, py, self.hangar_rect):
				menu_cb()
		elif self.stick_finger is None and px < self.width * 0.42 and py > self.height * 0.40:
			self.stick_finger = fid
			self._update_stick(px, py)

	def _pointer_move(self, fid, px, py):
		if fid in self.fingers:
			self.fingers[fid] = (px, py)
		if fid == self.stick_finger:
			self._update_stick(px, py)

	def _pointer_up(self, fid):
		self.fingers.pop(fid, None)
		if fid == self.stick_finger:
			self.stick_finger = None
			self.stick_dx = 0.0
			self.stick_dy = 0.0

	def handle_event(self, event, in_menu, mission, try_launch_cb, crashed, launch_cb, menu_cb):
		if event.type in (pygame.FINGERDOWN, pygame.FINGERMOTION, pygame.FINGERUP):
			self.active = True
			fid = (event.touch_id, event.finger_id)
			px, py = self._norm_pos(event)
			if event.type == pygame.FINGERDOWN:
				self._pointer_down(fid, px, py, in_menu, mission, try_launch_cb, crashed, launch_cb, menu_cb)
			elif event.type == pygame.FINGERMOTION:
				self._pointer_move(fid, px, py)
			elif event.type == pygame.FINGERUP:
				self._pointer_up(fid)

		elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
			px, py = event.pos
			if in_menu and self._in_rect(px, py, self.toggle_rect):
				self.toggle_dev_mode()
				return
			if self.active:
				self._pointer_down("mouse", px, py, in_menu, mission, try_launch_cb, crashed, launch_cb, menu_cb)
			elif in_menu:
				self._handle_menu_tap(px, py, mission, try_launch_cb)
			elif crashed:
				if self._in_rect(px, py, self.hangar_rect):
					menu_cb()
				else:
					launch_cb()

		elif event.type == pygame.MOUSEMOTION and self.active and "mouse" in self.fingers:
			self._pointer_move("mouse", *event.pos)

		elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.active:
			self._pointer_up("mouse")

	def _handle_menu_tap(self, px, py, mission, try_launch_cb):
		cx = self.width // 2
		if self._in_rect(px, py, self.tab_rect):
			mission.in_armory = not mission.in_armory
			return
		if self._in_rect(px, py, self.launch_rect):
			try_launch_cb()
			return
		if mission.in_armory:
			if 126 <= py <= 165:
				mission.cycle_weapon_cat(-1 if px < cx else 1)
			elif 178 <= py <= 425:
				row = int((py - 178) // 48)
				items = mission.weapon_lists[mission.current_weapon_cat]
				if 0 <= row < len(items):
					mission.selected_weapon_idx[mission.current_weapon_cat] = row
		else:
			if 126 <= py <= 154:
				mission.cycle_aircraft(-1 if px < cx else 1)
			elif 155 <= py <= 415:
				total = len(mission.aircraft_names)
				sel = mission.selected_aircraft_idx
				start = max(0, min(sel - 2, total - 5))
				row = int((py - 155) // 50)
				if 0 <= start + row < total:
					mission.selected_aircraft_idx = start + row
			elif 442 <= py <= 514:
				mission.cycle_difficulty(-1 if px < cx else 1)

	def _update_stick(self, px, py):
		dx = (px - self.stick_cx) / self.stick_r
		dy = (py - self.stick_cy) / self.stick_r
		mag = math.hypot(dx, dy)
		if mag > 1.0:
			dx /= mag
			dy /= mag
		self.stick_dx = dx if abs(dx) > 0.14 else 0.0
		self.stick_dy = dy if abs(dy) > 0.14 else 0.0

	def merge_into_pad(self, pad):
		if not self.active:
			return pad
		if abs(self.stick_dy) > abs(pad["pitch_axis"]):
			pad["pitch_axis"] = -self.stick_dy
		if abs(self.stick_dx) > abs(pad["throttle_axis"]):
			pad["throttle_axis"] = self.stick_dx

		held = set()
		for px, py in self.fingers.values():
			for name, (bx, by, br, _, _) in self.buttons.items():
				if math.hypot(px - bx, py - by) <= br * 1.25:
					held.add(name)

		just_pressed = held - self.prev_buttons
		self.prev_buttons = held

		if "fire_gun" in held:
			pad["fire_gun"] = True
		for act in ("fire_missile", "drop_bomb", "deploy_flares", "toggle_gear", "fire_special"):
			if act in just_pressed:
				pad[act] = True
		return pad

	def draw_menu_overlay(self, renderer):
		draw = renderer._draw
		x1, y1, x2, y2 = self.toggle_rect
		col = "#00FF66" if self.active else "#64748B"
		draw("rect", x1, y1, x2, y2, fill="#111C2E", outline=col, width=2)
		draw("text", (x1 + x2) // 2, (y1 + y2) // 2, text=f"TOUCH UI: {'ON' if self.active else 'OFF'}", fill=col, font=("Consolas", 10, "bold"))

		if self.active:
			tx1, ty1, tx2, ty2 = self.tab_rect
			draw("rect", tx1, ty1, tx2, ty2, fill="#16263E", outline="#00FFFF", width=1.5)
			lx1, ly1, lx2, ly2 = self.launch_rect
			draw("rect", lx1, ly1, lx2, ly2, fill="#064E3B", outline="#00FF66", width=2)

	def draw(self, renderer, crashed=False):
		if not self.active:
			return
		draw = renderer._draw

		if crashed:
			rx1, ry1, rx2, ry2 = self.retry_rect
			draw("rect", rx1, ry1, rx2, ry2, fill="#064E3B", outline="#00FF66", width=2)
			draw("text", (rx1 + rx2) // 2, (ry1 + ry2) // 2, text="↻ RETRY MISSION", fill="#00FF66", font=("Consolas", 12, "bold"))

			hx1, hy1, hx2, hy2 = self.hangar_rect
			draw("rect", hx1, hy1, hx2, hy2, fill="#1E293B", outline="#00FFFF", width=2)
			draw("text", (hx1 + hx2) // 2, (hy1 + hy2) // 2, text="⌂ HANGAR MENU", fill="#00FFFF", font=("Consolas", 12, "bold"))
			return

		cx, cy, r = self.stick_cx, self.stick_cy, self.stick_r
		draw("stipple_oval", cx - r, cy - r, cx + r, cy + r, fill="#0A0F14", stipple="gray50", outline="#00FF66", width=2.5)
		draw("line", cx - r + 10, cy, cx + r - 10, cy, fill="#14532D", width=1)
		draw("line", cx, cy - r + 10, cx, cy + r - 10, fill="#14532D", width=1)

		kx = cx + self.stick_dx * (r * 0.62)
		ky = cy + self.stick_dy * (r * 0.62)
		kr = int(r * 0.36)
		draw("oval", kx - kr, ky - kr, kx + kr, ky + kr, fill="#00FF66", outline="#FFFFFF", width=2)
		draw("text", cx, cy - r - 12, text="PITCH / THR", fill="#00FF66", font=("Consolas", 9, "bold"))

		for name, (bx, by, br, label, col) in self.buttons.items():
			pressed = name in self.prev_buttons
			draw("stipple_oval", bx - br, by - br, bx + br, by + br, fill=col if pressed else "#0A0F14", stipple="gray50", outline=col, width=2.5)
			draw("text", bx, by, text=label, fill="#090D16" if pressed else col, font=("Consolas", 10, "bold"))
