import math
import random
import pygame
import config as cfg


def _parse_color(col):
	if not col:
		return None
	if isinstance(col, tuple):
		return col
	if col.startswith("#"):
		h = col[1:]
		if len(h) == 6:
			return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
		if len(h) == 3:
			c0, c1, c2 = h
			return (int(c0 * 2, 16), int(c1 * 2, 16), int(c2 * 2, 16))
	c = pygame.Color(col)
	return (c.r, c.g, c.b)


class GameRenderer:
	def __init__(self, surface, world, width=cfg.SCREEN_WIDTH, height=cfg.SCREEN_HEIGHT):
		self.surface = surface
		self.world = world
		self.width = width
		self.height = height
		self.ground_height = cfg.GROUND_HEIGHT
		self._bg_color = (11, 19, 32)
		self._sky_cache_key = None
		self._sky_cache = None
		self._font_cache = {}
		self._text_cache = {}
		self._alpha_surfaces = {}

	def _get_font(self, font_spec):
		if isinstance(font_spec, tuple):
			_, size = font_spec[:2]
			bold = ("bold" in font_spec)
		else:
			size, bold = 10, False
		px_size = max(13, int(size * 1.48))
		key = (px_size, bold)
		if key not in self._font_cache:
			font = pygame.font.Font(None, px_size)
			font.set_bold(bold)
			self._font_cache[key] = font
		return self._font_cache[key]

	def _get_alpha_surface(self, w, h, rgb, alpha):
		w, h = max(1, int(w)), max(1, int(h))
		r, g, b = rgb[:3]
		key = (w, h, r, g, b, alpha)
		surf = self._alpha_surfaces.get(key)
		if surf is None:
			if len(self._alpha_surfaces) > 64:
				self._alpha_surfaces.clear()
			surf = pygame.Surface((w, h), pygame.SRCALPHA)
			surf.fill((r, g, b, alpha))
			self._alpha_surfaces[key] = surf
		return surf

	def _set_bg(self, color):
		c = _parse_color(color)
		if c is not None:
			self._bg_color = c
			self.surface.fill(c)

	def _begin_frame(self):
		pass

	def _end_frame(self):
		pass

	def _update_stars(self, visible_count):
		count = min(visible_count, len(self.world.stars))
		for i in range(count):
			s = self.world.stars[i]
			pygame.draw.ellipse(self.surface, (226, 232, 240), pygame.Rect(int(s.x), int(s.y), max(1, int(s.size)), max(1, int(s.size))))

	def _draw(self, kind, *coords, **opts):
		fill = _parse_color(opts.get("fill", ""))
		outline = _parse_color(opts.get("outline", ""))
		width = max(1, int(round(opts.get("width", 1.0))))

		if kind in ("rect", "stipple_rect"):
			x1, y1, x2, y2 = coords
			rx, ry = int(min(x1, x2)), int(min(y1, y2))
			rw, rh = max(1, int(abs(x2 - x1))), max(1, int(abs(y2 - y1)))
			rect = pygame.Rect(rx, ry, rw, rh)
			if fill is not None:
				if kind == "stipple_rect" or opts.get("stipple"):
					alpha = 85 if opts.get("stipple") == "gray25" else 145
					self.surface.blit(self._get_alpha_surface(rw, rh, fill, alpha), (rx, ry))
				else:
					pygame.draw.rect(self.surface, fill, rect)
			if outline is not None:
				pygame.draw.rect(self.surface, outline, rect, width)

		elif kind in ("oval", "stipple_oval"):
			x1, y1, x2, y2 = coords
			rx, ry = int(min(x1, x2)), int(min(y1, y2))
			rw, rh = max(1, int(abs(x2 - x1))), max(1, int(abs(y2 - y1)))
			rect = pygame.Rect(rx, ry, rw, rh)
			if fill is not None:
				if kind == "stipple_oval" or opts.get("stipple"):
					alpha = 70 if opts.get("stipple") == "gray25" else 130
					fr, fg, fb = fill[:3]
					s = pygame.Surface((rw, rh), pygame.SRCALPHA)
					pygame.draw.ellipse(s, (fr, fg, fb, alpha), pygame.Rect(0, 0, rw, rh))
					self.surface.blit(s, (rx, ry))
				else:
					pygame.draw.ellipse(self.surface, fill, rect)
			if outline is not None:
				pygame.draw.ellipse(self.surface, outline, rect, width)

		elif kind == "poly":
			pts = [(float(coords[i]), float(coords[i + 1])) for i in range(0, len(coords) - 1, 2)]
			if len(pts) >= 3:
				if fill is not None:
					pygame.draw.polygon(self.surface, fill, pts)
				if outline is not None:
					pygame.draw.polygon(self.surface, outline, pts, width)

		elif kind == "line":
			pts = [(float(coords[i]), float(coords[i + 1])) for i in range(0, len(coords) - 1, 2)]
			dash = opts.get("dash")
			if len(pts) >= 2 and fill is not None:
				if dash and len(pts) == 2:
					(x1, y1), (x2, y2) = pts
					total = math.hypot(x2 - x1, y2 - y1)
					if total > 0:
						on_len = max(2, dash[:1][0])
						off_len = max(2, dash[1:2][0] if len(dash) > 1 else on_len)
						step = on_len + off_len
						dx, dy = (x2 - x1) / total, (y2 - y1) / total
						dist = 0.0
						while dist < total:
							seg_end = min(total, dist + on_len)
							pygame.draw.line(self.surface, fill, (x1 + dx * dist, y1 + dy * dist), (x1 + dx * seg_end, y1 + dy * seg_end), width)
							dist += step
				else:
					pygame.draw.lines(self.surface, fill, False, pts, width)

		elif kind == "arc":
			x1, y1, x2, y2 = coords
			rx, ry = int(min(x1, x2)), int(min(y1, y2))
			rw, rh = max(1, int(abs(x2 - x1))), max(1, int(abs(y2 - y1)))
			rect = pygame.Rect(rx, ry, rw, rh)
			start_deg = float(opts.get("start", 0.0))
			extent_deg = float(opts.get("extent", 90.0))
			a1 = math.radians(start_deg)
			a2 = math.radians(start_deg + extent_deg)
			if fill is not None:
				pygame.draw.ellipse(self.surface, fill, rect)
			col = outline if outline is not None else fill
			if col is not None:
				pygame.draw.arc(self.surface, col, rect, min(a1, a2), max(a1, a2), width)

		elif kind == "text":
			raw_x, raw_y = coords[:2]
			tx, ty = float(raw_x), float(raw_y)
			text = str(opts.get("text", ""))
			if not text:
				return
			col = fill if fill is not None else (255, 255, 255)
			font_spec = opts.get("font", ("Consolas", 10))
			anchor = opts.get("anchor", "center")
			default_justify = "right" if anchor in ("e", "ne", "se") else ("left" if anchor in ("w", "nw", "sw") else "center")
			justify = opts.get("justify", default_justify)
			font = self._get_font(font_spec)
			lines = text.split("\n")
			line_h = font.get_linesize()
			rendered = []
			max_w = 0
			for line in lines:
				ckey = (font_spec, col, line)
				surf = self._text_cache.get(ckey)
				if surf is None:
					if len(self._text_cache) > 512:
						self._text_cache.clear()
					surf = font.render(line, True, col)
					self._text_cache[ckey] = surf
				rendered.append(surf)
				if surf.get_width() > max_w:
					max_w = surf.get_width()
			total_h = line_h * len(rendered)

			if anchor in ("w", "nw", "sw"):
				bx = tx
			elif anchor in ("e", "ne", "se"):
				bx = tx - max_w
			else:
				bx = tx - max_w * 0.5

			if "n" in anchor:
				by = ty
			elif "s" in anchor:
				by = ty - total_h
			else:
				by = ty - total_h * 0.5

			for idx, surf in enumerate(rendered):
				if justify == "right":
					lx = bx + (max_w - surf.get_width())
				elif justify == "center":
					lx = bx + (max_w - surf.get_width()) * 0.5
				else:
					lx = bx
				self.surface.blit(surf, (int(lx), int(by + idx * line_h)))

	def resize(self, width, height):
		if width > 100 and height > 100 and (width != self.width or height != self.height):
			self.width = width
			self.height = height
			self._sky_cache_key = None

	def draw_sky_atmosphere(self, altitude, weather="CLEAR DAY", nuke_timer=0.0):
		if nuke_timer > 0:
			self._set_bg("#FFFFFF" if nuke_timer > 0.14 else "#FDE047")
			return
		if self.world.lightning_timer > 0:
			self._set_bg("#B8D4F0")
			return
		if altitude >= cfg.SPACE_ALT:
			self._set_bg("#03040C")
			return

		key = (int(altitude // 12), weather, self.height)
		if key != self._sky_cache_key:
			alt_t = min(1.0, altitude / cfg.STRATOSPHERE_ALT)
			space_t = max(0.0, min(1.0, (altitude - cfg.STRATOSPHERE_ALT) / (cfg.SPACE_ALT - cfg.STRATOSPHERE_ALT)))
			if weather == "GOLDEN SUNSET":
				top = (int(42 - 38 * alt_t), int(58 - 52 * alt_t), int(112 - 96 * alt_t))
				hor = (int(248 - 220 * alt_t), int(122 - 102 * alt_t), int(68 - 40 * alt_t))
			elif weather == "NIGHT RAID":
				top = (4, 8, 22)
				hor = (int(16 - 10 * alt_t), int(32 - 22 * alt_t), int(64 - 44 * alt_t))
			elif weather == "THUNDERSTORM":
				top = (22, 28, 38)
				hor = (int(62 - 42 * alt_t), int(74 - 50 * alt_t), int(88 - 56 * alt_t))
			else:
				top = (int(38 - 34 * alt_t), int(105 - 95 * alt_t), int(195 - 175 * alt_t))
				hor = (int(168 - 145 * alt_t), int(218 - 188 * alt_t), int(248 - 180 * alt_t))

			inv = 1.0 - space_t
			tr, tg, tb = (int(c * inv) for c in top)
			hr, hg, hb = (int(c * inv) for c in hor)
			bg_hex = f"#{tr:02x}{tg:02x}{tb:02x}"
			bands = 6
			band_h = self.height / bands
			rects = []
			for i in range(1, bands):
				t = (i / (bands - 1)) ** 1.35
				r = int(tr + (hr - tr) * t)
				g = int(tg + (hg - tg) * t)
				b = int(tb + (hb - tb) * t)
				rects.append((int(i * band_h), int((i + 1) * band_h) + 2, f"#{r:02x}{g:02x}{b:02x}"))
			self._sky_cache_key = key
			self._sky_cache = (bg_hex, rects)

		bg_hex, rects = self._sky_cache
		self._set_bg(bg_hex)
		draw = self._draw
		w = self.width
		for y1, y2, col in rects:
			draw("rect", 0, y1, w, y2, fill=col, outline="")

		if weather in ("CLEAR DAY", "GOLDEN SUNSET"):
			sx = w * 0.78
			sy = (self.height * 0.42 if weather == "GOLDEN SUNSET" else self.height * 0.18) + altitude * 0.06
			corona = "#FDBA74" if weather == "GOLDEN SUNSET" else "#E0F2FE"
			core = "#FEF08A" if weather == "GOLDEN SUNSET" else "#FFFFFF"
			draw("stipple_oval", sx - 64, sy - 64, sx + 64, sy + 64, fill=corona, stipple="gray25", outline="")
			draw("stipple_oval", sx - 36, sy - 36, sx + 36, sy + 36, fill=corona, stipple="gray50", outline="")
			draw("oval", sx - 19, sy - 19, sx + 19, sy + 19, fill=core, outline="")
		elif weather == "NIGHT RAID":
			mx, my = w * 0.80, self.height * 0.18
			draw("stipple_oval", mx - 32, my - 32, mx + 32, my + 32, fill="#94A3B8", stipple="gray25", outline="")
			draw("oval", mx - 15, my - 15, mx + 15, my + 15, fill="#F1F5F9", outline="#CBD5E1")
	def alt_to_screen_y(self, alt, camera_y_offset):
		return self.height - self.ground_height - 15 - (alt - camera_y_offset) + self.world.shake_y

	def rotate_points(self, cx, cy, points, angle_deg):
		rad = math.radians(angle_deg)
		cos_a, sin_a = math.cos(rad), math.sin(rad)
		return [c for px, py in points for c in (cx + (px * cos_a - py * sin_a), cy + (px * sin_a + py * cos_a))]

	def draw_fighter_jet(self, plane, cx, cy):
		draw = self._draw
		rot = self.rotate_points
		angle_deg = -plane.pitch
		bank = plane.bank
		hp_ratio = plane.hp_ratio
		name = plane.preset_name

		if plane.reentry_heat > 0.05 and not plane.crashed:
			heat_r = 30 + plane.reentry_heat * 20
			plasma_pts = [(34, -heat_r * 0.72), (62 + plane.reentry_heat * 12, 0), (34, heat_r * 0.72), (48, 0)]
			draw("poly", *rot(cx, cy, plasma_pts, angle_deg), fill="#FF4500" if plane.reentry_heat < 0.6 else "#FFD700", outline="#FF2200", width=2)

		if plane.throttle > 8 and not plane.crashed:
			t_norm = plane.throttle / 100.0
			flame_len = 16 + (t_norm * 54) + random.randint(-4, 5)
			if name in ("X-37 Orbital Valkyrie", "ADF-01 Falken"):
				outer_col, mid_col = "#7C3AED", "#22D3EE"
			elif name == "SR-71 Blackbird":
				outer_col, mid_col = "#E11D48", "#FBBF24"
			else:
				outer_col = "#2563EB" if plane.throttle > 82 else "#EA580C"
				mid_col = "#38BDF8" if plane.throttle > 82 else "#FACC15"

			draw("poly", *rot(cx, cy, [(-38, -4.5), (-38 - flame_len, 0), (-38, 4.5)], angle_deg), fill=outer_col, outline="")
			draw("poly", *rot(cx, cy, [(-38, -2.5), (-38 - flame_len * 0.68, 0), (-38, 2.5)], angle_deg), fill=mid_col, outline="")

			if plane.throttle > 68:
				for step in (0.20, 0.42, 0.64):
					dx_pos = -38 - flame_len * step
					dw = 4.2 * (1.0 - step * 0.55)
					diamond = [(dx_pos + dw, 0), (dx_pos, -dw * 0.65), (dx_pos - dw, 0), (dx_pos, dw * 0.65)]
					draw("poly", *rot(cx, cy, diamond, angle_deg), fill="#FFFFFF", outline="")

		if bank > 0.12 and name != "B-2 Spirit Stealth":
			far_span = 16 * bank
			far_wing = [(-20, -3), (-6, -3 - far_span), (6, -3 - far_span), (14, -3)]
			draw("poly", *rot(cx, cy, far_wing, angle_deg), fill="#1E293B", outline="#0F172A")

		if plane.gear_progress > 0.05:
			drop = 15 * plane.gear_progress
			for gx in (22, -14):
				draw("line", *rot(cx, cy, [(gx, 4), (gx - 2, 4 + drop)], angle_deg), fill="#CBD5E1", width=2.5)
				wx, wy = rot(cx, cy, [(gx - 2, 4 + drop)], angle_deg)
				draw("oval", wx - 4.5, wy - 4.5, wx + 4.5, wy + 4.5, fill="#0F172A", outline="#94A3B8")

		damage_deform = 0.62 if hp_ratio < 0.35 else 1.0
		tail_h = (22 * damage_deform) - abs(bank) * 4
		tail_shift = bank * 3.5

		if name != "B-2 Spirit Stealth":
			if name in ("YF-23 Black Widow", "F-22 Raptor"):
				tail = [(-36, -5), (-32, -tail_h * 0.9 + tail_shift), (-20, -tail_h * 0.9 + tail_shift), (-14, -5)]
			elif name in ("F-15 Strike Eagle", "MiG-29 Fulcrum", "F/A-18 Super Hornet"):
				tail_back = [(-38, -6), (-42, -tail_h + tail_shift - 2), (-29, -tail_h + tail_shift - 2), (-18, -6)]
				draw("poly", *rot(cx, cy, tail_back, angle_deg), fill="#27303F", outline="#0F172A")
				tail = [(-33, -6), (-36, -tail_h + tail_shift), (-23, -tail_h + tail_shift), (-13, -6)]
			elif name == "X-37 Orbital Valkyrie":
				tail = [(-38, -6), (-44, -tail_h * 1.05 + tail_shift), (-30, -tail_h * 1.05 + tail_shift), (-16, -6)]
			elif name == "SR-71 Blackbird":
				tail = [(-36, -4), (-34, -tail_h * 0.78 + tail_shift), (-22, -tail_h * 0.78 + tail_shift), (-14, -4)]
			else:
				tail = [(-35, -6), (-40, -tail_h + tail_shift), (-26, -tail_h + tail_shift), (-15, -6)]

			draw("poly", *rot(cx, cy, tail, angle_deg), fill="#334155", outline="#0F172A")
			if hp_ratio >= 0.35:
				tail_tip = [(-39, -tail_h + tail_shift + 3), (-40, -tail_h + tail_shift), (-26, -tail_h + tail_shift), (-25, -tail_h + tail_shift + 3)]
				draw("poly", *rot(cx, cy, tail_tip, angle_deg), fill=plane.accent_color, outline="")

		body_color = "#7F1D1D" if plane.crashed else plane.body_color
		if name == "B-2 Spirit Stealth":
			fuselage = [(-34, -2), (-18, -6), (12, -5), (44, 2), (10, 6), (-18, 4), (-26, 7), (-34, 2)]
			draw("poly", *rot(cx, cy, fuselage, angle_deg), fill=body_color, outline="#090D16", width=1.5)
		elif name == "SR-71 Blackbird":
			fuselage = [(-44, -3), (-34, -5), (22, -5), (62, 1), (22, 4), (-36, 4), (-44, 2)]
			draw("poly", *rot(cx, cy, fuselage, angle_deg), fill=body_color, outline="#F97316", width=1)
		elif name == "A-10 Thunderbolt II":
			fuselage = [(-38, -5), (-32, -8), (16, -8), (34, -3), (44, 1), (32, 6), (-32, 6), (-38, 3)]
			draw("poly", *rot(cx, cy, fuselage, angle_deg), fill=body_color, outline="#0F172A", width=1.5)
			draw("poly", *rot(cx, cy, [(-26, -13), (-8, -13), (-6, -7), (-28, -7)], angle_deg), fill="#364018", outline="#0F172A")
			draw("line", *rot(cx, cy, [(42, 3), (52, 4)], angle_deg), fill="#CBD5E1", width=3)
		elif name == "X-37 Orbital Valkyrie":
			fuselage = [(-38, -6), (-32, -10), (14, -10), (34, -5), (52, 2), (32, 8), (-34, 8), (-38, 5)]
			draw("poly", *rot(cx, cy, fuselage, angle_deg), fill="#F1F5F9", outline="#0F172A", width=1.5)
			draw("poly", *rot(cx, cy, [(-36, 4), (34, 4), (52, 2), (32, 8), (-34, 8)], angle_deg), fill="#0F172A", outline="")
		elif name in ("Su-57 Felon", "ADF-01 Falken"):
			fuselage = [(-39, -4), (-32, -7), (15, -7), (32, -3), (55, 1), (30, 5), (-33, 5), (-39, 3)]
			draw("poly", *rot(cx, cy, fuselage, angle_deg), fill=body_color, outline="#0F172A", width=1.5)
			draw("poly", *rot(cx, cy, [(14, 0), (22, 6), (28, 6), (25, 0)], angle_deg), fill=plane.accent_color, outline="#0F172A")
		else:
			fuselage = [(-38, -4), (-33, -7), (12, -7), (28, -3), (50, 1), (28, 5), (8, 7), (-18, 6), (-33, 5), (-38, 3)]
			draw("poly", *rot(cx, cy, fuselage, angle_deg), fill=body_color, outline="#0F172A", width=1.5)

		if name not in ("X-37 Orbital Valkyrie", "B-2 Spirit Stealth", "SR-71 Blackbird"):
			draw("poly", *rot(cx, cy, [(-31, -6), (11, -6), (25, -3), (-31, -3.5)], angle_deg), fill="#94A3B8", outline="")
			draw("poly", *rot(cx, cy, [(34, -2), (52, 1), (34, 4)], angle_deg), fill="#1E293B", outline="")
			draw("line", *rot(cx, cy, [(33, -2), (33, 4)], angle_deg), fill="#475569", width=1)

		if hp_ratio < 0.65:
			draw("poly", *rot(cx, cy, [(-26, -4), (-14, -6), (-10, 2), (-24, 3)], angle_deg), fill="#1E1B18", outline="")
			draw("line", *rot(cx, cy, [(-18, -5), (-12, 0), (-16, 4)], angle_deg), fill="#F97316" if hp_ratio < 0.35 else "#090D16", width=1.5)
		if hp_ratio < 0.35:
			draw("poly", *rot(cx, cy, [(4, -3), (18, -4), (15, 4), (2, 3)], angle_deg), fill="#171717", outline="#EF4444")

		if name not in ("B-2 Spirit Stealth", "SR-71 Blackbird"):
			draw("poly", *rot(cx, cy, [(2, 4), (16, 4), (13, 8), (0, 8)], angle_deg), fill="#1E293B", outline="#090D16")

		near_span = max(3.0, 13.0 + bank * 6.5 + (-3.5 if hp_ratio < 0.35 else 0.0))
		if name in ("Su-57 Felon", "ADF-01 Falken"):
			wing, rail = [(-18, 1), (4, near_span + 3), (16, near_span + 3), (9, 1)], [(3, near_span + 3), (17, near_span + 3)]
		elif name == "A-10 Thunderbolt II":
			wing, rail = [(-14, 1), (-12, near_span + 4), (6, near_span + 4), (8, 1)], [(-13, near_span + 4), (7, near_span + 4)]
		elif name == "B-2 Spirit Stealth":
			wing, rail = [(-26, 2), (-10, near_span + 4), (4, near_span + 4), (26, 2)], [(-10, near_span + 4), (4, near_span + 4)]
		elif name in ("YF-23 Black Widow", "F-22 Raptor", "SR-71 Blackbird"):
			wing, rail = [(-28, 1), (-8, near_span + 1), (4, near_span + 1), (18, 1)], [(-9, near_span + 1), (5, near_span + 1)]
		elif name == "X-37 Orbital Valkyrie":
			wing, rail = [(-34, 2), (-14, near_span + 3), (4, near_span + 3), (24, 2)], [(-15, near_span + 3), (5, near_span + 3)]
		else:
			wing, rail = [(-22, 1), (-9, near_span), (6, near_span), (11, 1)], [(-11, near_span), (8, near_span)]

		wing_col = "#CBD5E1" if name == "X-37 Orbital Valkyrie" else ("#14171F" if name == "B-2 Spirit Stealth" else "#334155")
		draw("poly", *rot(cx, cy, wing, angle_deg), fill=wing_col, outline="#0F172A")
		draw("line", *rot(cx, cy, rail, angle_deg), fill=plane.accent_color, width=2.5)

		if not plane.crashed and int(self.world.time * 4) % 2 == 0:
			nx, ny = rot(cx, cy, rail[:1], angle_deg)
			draw("oval", nx - 2.5, ny - 2.5, nx + 2.5, ny + 2.5, fill="#22C55E", outline="")

		if name == "X-37 Orbital Valkyrie":
			canopy, canopy_col = [(16, -9), (22, -11), (31, -8), (34, -5)], "#FACC15"
		elif name == "ADF-01 Falken":
			canopy, canopy_col = [(8, -6), (18, -9), (34, -5), (28, -3)], "#22D3EE"
		elif name == "B-2 Spirit Stealth":
			canopy, canopy_col = [(12, -5), (18, -7), (28, -4), (24, -3)], "#C084FC"
		else:
			canopy, canopy_col = [(4, -7), (11, -13.5), (22, -12.5), (28, -5)], "#0284C7"
		draw("poly", *rot(cx, cy, canopy, angle_deg), fill=canopy_col, outline="#0F172A")
		draw("poly", *rot(cx, cy, [(10, -11.8), (20, -11.2), (18, -9.2), (9, -9.8)], angle_deg), fill="#E0F2FE", outline="")
	def draw_enemy_jet(self, cx, cy):
		draw = self._draw
		flame_len = 18 + random.randint(-3, 5)
		draw("poly", cx + 36, cy - 3, cx + 36 + flame_len, cy, cx + 36, cy + 3, fill="#FF3300", outline="#FFFF00")
		fuselage = [(36, -4), (31, -7), (-12, -7), (-28, -3), (-48, 1), (-28, 5), (31, 5), (36, 3)]
		draw("poly", *[c for px, py in fuselage for c in (cx + px, cy + py)], fill="#7F1D1D", outline="#0F172A", width=1.5)
		draw("line", cx - 24, cy, cx + 28, cy, fill="#EF4444", width=2)
		draw("poly", cx + 34, cy - 6, cx + 38, cy - 22, cx + 24, cy - 22, cx + 16, cy - 6, fill="#450A0A", outline="#0F172A")
		draw("poly", cx + 22, cy + 1, cx + 7, cy + 13, cx - 8, cy + 13, cx - 10, cy + 1, fill="#991B1B", outline="#0F172A")
		draw("poly", cx - 4, cy - 7, cx - 11, cy - 13, cx - 22, cy - 12, cx - 26, cy - 5, fill="#FACC15", outline="#0F172A")

	def draw_slow_gunship(self, cx, cy):
		draw = self._draw
		draw("oval", cx - 48, cy - 4, cx - 38, cy + 4, fill="#F97316", outline="")
		draw("rect", cx - 44, cy - 10, cx + 34, cy + 10, fill="#3F4E26", outline="#0F172A", width=1.5)
		draw("rect", cx - 40, cy - 4, cx + 30, cy + 2, fill="#556B2F", outline="")
		draw("poly", cx + 34, cy - 10, cx + 52, cy + 2, cx + 34, cy + 10, fill="#2E3A1B", outline="#0F172A")
		draw("poly", cx - 44, cy - 10, cx - 50, cy - 26, cx - 34, cy - 26, cx - 24, cy - 10, fill="#2E3A1B", outline="#0F172A")
		draw("poly", cx - 16, cy + 2, cx - 2, cy + 18, cx + 15, cy + 18, cx + 20, cy + 2, fill="#1F2811", outline="#0F172A")
		draw("rect", cx + 24, cy - 8, cx + 36, cy - 2, fill="#F59E0B", outline="#0F172A")

	def draw_orbital_satellite(self, sat, cx, cy):
		draw = self._draw
		wing_h = 16 + 10 * abs(math.cos(math.radians(sat.panel_angle)))
		draw("rect", cx - 10, cy - wing_h - 8, cx + 10, cy - 8, fill="#1E3A8A", outline="#38BDF8", width=1.5)
		draw("rect", cx - 10, cy + 8, cx + 10, cy + wing_h + 8, fill="#1E3A8A", outline="#38BDF8", width=1.5)
		draw("line", cx, cy - wing_h - 8, cx, cy + wing_h + 8, fill="#CBD5E1", width=2)
		draw("rect", cx - 12, cy - 9, cx + 12, cy + 9, fill="#D97706", outline="#FDE047", width=1.5)
		draw("arc", cx - 22, cy - 10, cx - 8, cy + 10, start=90, extent=180, fill="#E2E8F0", outline="#FFFFFF")
		draw("oval", cx + 10, cy - 3, cx + 16, cy + 3, fill="#22C55E", outline="")
		draw("text", cx, cy - wing_h - 18, text="RECON SAT [+1000₵]", fill="#38BDF8", font=("Consolas", 8, "bold"))

	def draw_space_drone(self, cx, cy):
		draw = self._draw
		flame = 22 + random.randint(-4, 6)
		draw("poly", cx + 30, cy - 3, cx + 30 + flame, cy, cx + 30, cy + 3, fill="#A855F7", outline="#00FFFF")
		hull = [(-44, 0), (-14, -9), (26, -7), (34, 0), (26, 7), (-14, 9)]
		draw("poly", *[c for px, py in hull for c in (cx + px, cy + py)], fill="#1E1B4B", outline="#38BDF8", width=1.5)
		draw("poly", cx - 18, cy, cx + 12, cy - 16, cx + 22, cy, fill="#312E81", outline="#818CF8")
		draw("poly", cx - 18, cy, cx + 12, cy + 16, cx + 22, cy, fill="#312E81", outline="#818CF8")
		draw("oval", cx - 26, cy - 3, cx - 14, cy + 3, fill="#FF0055", outline="#FFFF00")

	def draw_boss_fortress(self, boss, cx, cy):
		draw = self._draw
		draw("poly", cx + 80, cy - 6, cx + 115 + random.randint(0, 12), cy, cx + 80, cy + 6, fill="#FF4500", outline="#FFFF00")
		hull = [(84, -14), (65, -24), (-45, -24), (-92, -6), (-108, 4), (-75, 18), (65, 18), (84, 10)]
		draw("poly", *[c for px, py in hull for c in (cx + px, cy + py)], fill="#1E293B", outline="#090D16", width=2)
		draw("line", cx - 80, cy, cx + 75, cy, fill="#475569", width=2)
		draw("poly", cx - 35, cy - 24, cx - 20, cy - 38, cx + 15, cy - 38, cx + 28, cy - 24, fill="#475569", outline="#0F172A")
		draw("poly", cx + 55, cy - 24, cx + 75, cy - 48, cx + 88, cy - 48, cx + 80, cy - 24, fill="#991B1B", outline="#0F172A")
		draw("oval", cx - 65, cy - 6, cx - 42, cy + 8, fill="#EF4444", outline="#FACC15", width=2)
		draw("rect", cx - 45, cy + 14, cx - 10, cy + 24, fill="#0F172A", outline="#EF4444")

		bar_w = 170
		hp_ratio = max(0.0, boss.hp / boss.max_hp)
		enraged = hp_ratio <= 0.5
		bar_col = "#FF8C00" if enraged else "#FF2222"
		title = f"⚠ SKY FORTRESS [ENRAGED]: {boss.hp}/{boss.max_hp} HP ⚠" if enraged else f"SKY FORTRESS: {boss.hp}/{boss.max_hp} HP"
		draw("rect", cx - bar_w // 2, cy - 64, cx + bar_w // 2, cy - 52, fill="#111111", outline="#FFFF00" if enraged else "white")
		draw("rect", cx - bar_w // 2 + 2, cy - 62, cx - bar_w // 2 + int((bar_w - 4) * hp_ratio), cy - 54, fill=bar_col, outline="")
		draw("text", cx, cy - 74, text=title, fill="#FF6600" if enraged else "#FFFF00", font=("Consolas", 10, "bold"))
	def draw_aircraft_carrier(self, carrier, ground_y):
		draw = self._draw
		cx = carrier["x"]
		hw = carrier["half_w"]
		water_hw = carrier.get("water_half_w", 950.0)
		if cx < -water_hw - 80 or cx > self.width + water_hw + 80:
			return

		water_left = max(0, cx - water_hw)
		water_right = min(self.width, cx + water_hw)
		if water_right > water_left:
			draw("rect", water_left, ground_y, water_right, self.height, fill="#082F49", outline="")
			draw("rect", water_left, ground_y, water_right, ground_y + 12, fill="#0284C7", outline="")
			wave_shift = (self.world.time * 28.0) % 60
			for wx in range(int(water_left + wave_shift), int(water_right - 20), 60):
				draw("line", wx, ground_y + 5, wx + 22, ground_y + 5, fill="#BAE6FD", width=1.5)

		if cx < -hw - 80 or cx > self.width + hw + 80:
			return

		deck_y = ground_y - carrier["deck_alt"]
		draw("rect", cx + 25, deck_y - 34, cx + 78, deck_y, fill="#475569", outline="#0F172A", width=1.5)
		draw("rect", cx + 32, deck_y - 26, cx + 70, deck_y - 18, fill="#38BDF8", outline="#0F172A")
		draw("line", cx + 52, deck_y - 34, cx + 52, deck_y - 52, fill="#CBD5E1", width=2)
		draw("oval", cx + 49, deck_y - 55, cx + 55, deck_y - 49, fill="#EF4444", outline="")

		hull_pts = [cx - hw + 18, ground_y + 6, cx - hw - 12, deck_y + 4, cx + hw + 22, deck_y + 4, cx + hw - 16, ground_y + 6]
		draw("poly", *hull_pts, fill="#334155", outline="#0F172A", width=2)
		draw("rect", cx - hw - 16, deck_y - 3, cx + hw + 24, deck_y + 4, fill="#1E293B", outline="#94A3B8", width=1)

		for sx in range(int(cx - hw + 12), int(cx + hw - 10), 34):
			draw("line", sx, deck_y, sx + 16, deck_y, fill="#FACC15", width=2)
		for wx in (-125, -100, -75, -50):
			draw("line", cx + wx, deck_y - 4, cx + wx, deck_y + 2, fill="#EF4444", width=2)

		beacon_col = "#22C55E" if not carrier["serviced"] else "#64748B"
		draw("oval", cx - hw - 14, deck_y - 12, cx - hw - 4, deck_y - 2, fill=beacon_col, outline="#FFFFFF")
		if not carrier["serviced"]:
			stern_x = cx - hw - 10
			draw("line", stern_x - 360, deck_y - 95, stern_x, deck_y - 4, fill="#22C55E", width=2, dash=(8, 6))
		draw("text", cx, deck_y + 16, text="CVN-76 REARM & REPAIR DECK", fill="#38BDF8", font=("Consolas", 9, "bold"))

	def draw_refueling_tanker(self, tanker, plane, camera_y_offset):
		draw = self._draw
		tx = tanker["x"]
		ty = self.alt_to_screen_y(tanker["alt"], camera_y_offset)
		if tx < -220 or tx > self.width + 220 or ty < -120 or ty > self.height + 120:
			return

		draw("poly", tx - 18, ty - 4, tx - 46, ty - 28, tx - 28, ty - 28, tx + 12, ty - 4, fill="#64748B", outline="#1E293B")
		draw("poly", tx - 12, ty + 4, tx - 38, ty + 24, tx - 18, ty + 24, tx + 18, ty + 4, fill="#475569", outline="#0F172A")
		draw("rect", tx - 24, ty + 14, tx - 6, ty + 20, fill="#1E293B", outline="#94A3B8")

		hull = [(tx - 78, ty - 6), (tx - 65, ty - 11), (tx + 54, ty - 11), (tx + 82, ty - 2), (tx + 88, ty + 4), (tx + 54, ty + 9), (tx - 68, ty + 9), (tx - 78, ty + 4)]
		draw("poly", *[c for pt in hull for c in pt], fill="#94A3B8", outline="#1E293B", width=1.5)
		draw("line", tx - 64, ty, tx + 68, ty, fill="#0284C7", width=3)
		draw("poly", tx - 74, ty - 10, tx - 86, ty - 36, tx - 66, ty - 36, tx - 52, ty - 10, fill="#64748B", outline="#1E293B")
		draw("poly", tx + 60, ty - 9, tx + 74, ty - 9, tx + 81, ty - 3, tx + 62, ty - 3, fill="#38BDF8", outline="#0F172A")

		drogue_x = tx - 115.0
		drogue_y = self.alt_to_screen_y(tanker["alt"] - 24.0, camera_y_offset)
		draw("line", tx - 74, ty + 7, drogue_x, drogue_y, fill="#CBD5E1", width=2.5)
		basket_col = "#22C55E" if not tanker["serviced"] else "#38BDF8"
		draw("poly", drogue_x + 6, drogue_y - 4, drogue_x - 8, drogue_y - 9, drogue_x - 8, drogue_y + 9, drogue_x + 6, drogue_y + 4, fill=basket_col, outline="#FFFFFF")

		if plane.refueling and not plane.crashed:
			plane_y = self.alt_to_screen_y(plane.altitude, camera_y_offset)
			rad = math.radians(-plane.pitch)
			nose_x = plane.x + 42 * math.cos(rad)
			nose_y = plane_y + 42 * math.sin(rad)
			draw("line", drogue_x, drogue_y, nose_x, nose_y, fill="#22C55E", width=3, dash=(6, 4))
			draw("text", tx, ty - 48, text="⛽ REFUELING & REPAIRING (+18 HP/s) ⛽", fill="#22C55E", font=("Consolas", 10, "bold"))
		else:
			status = "READY" if not tanker["serviced"] else "REPAIR ONLY"
			draw("text", tx, ty - 48, text=f"KC-135 TANKER [{status}]", fill="#38BDF8", font=("Consolas", 9, "bold"))

	def draw_cloud(self, cx, screen_y, size, weather="CLEAR DAY"):
		draw = self._draw
		if weather == "GOLDEN SUNSET":
			shadow_col, mid_col, top_col = "#7C2D12", "#FDBA74", "#FEF3C7"
		elif weather == "NIGHT RAID":
			shadow_col, mid_col, top_col = "#0F172A", "#1E293B", "#334155"
		elif weather == "THUNDERSTORM":
			shadow_col, mid_col, top_col = "#1E293B", "#334155", "#475569"
		else:
			shadow_col, mid_col, top_col = "#94A3B8", "#E2E8F0", "#FFFFFF"

		draw("oval", cx + 4, screen_y + size * 0.28, cx + size * 1.48, screen_y + size * 0.72, fill=shadow_col, outline="")
		draw("oval", cx - 4, screen_y + size * 0.14, cx + size * 0.78, screen_y + size * 0.62, fill=mid_col, outline="")
		draw("oval", cx + size * 0.72, screen_y + size * 0.14, cx + size * 1.54, screen_y + size * 0.62, fill=mid_col, outline="")
		draw("oval", cx + size * 0.28, screen_y - size * 0.04, cx + size * 1.18, screen_y + size * 0.56, fill=top_col, outline="")

	def draw_explosion(self, ex, ey, exp):
		draw = self._draw
		progress = min(1.0, exp.age / exp.max_age)
		r = exp.radius
		if exp.is_nuke:
			draw("oval", ex - r * 1.45, ey - r * 1.45, ex + r * 1.45, ey + r * 1.45, fill="", outline="#FDE047", width=3)
			draw("oval", ex - r * 1.15, ey - r * 1.15, ex + r * 1.15, ey + r * 1.15, fill="", outline="#FB923C", width=2)
		draw("oval", ex - r, ey - r, ex + r, ey + r, fill="#292524", outline="#44403C")
		if progress < 0.85:
			r2 = r * (0.85 - progress * 0.3)
			draw("oval", ex - r2, ey - r2, ex + r2, ey + r2, fill="#EA580C", outline="#F97316")
		if progress < 0.55:
			r3 = r * (0.6 - progress * 0.5)
			draw("oval", ex - r3, ey - r3, ex + r3, ey + r3, fill="#FACC15", outline="")
		if progress < 0.30:
			r4 = r * (0.35 - progress * 0.6)
			draw("oval", ex - r4, ey - r4, ex + r4, ey + r4, fill="#FFFFFF", outline="")
	def draw_cockpit_radar(self, plane, weapons, enemies, carrier=None, tanker=None):
		r = 62
		rcx = self.width - 88
		rcy = 225
		max_range = 2400.0
		inv_range = 1.0 / max_range

		self._draw("oval", rcx - r - 4, rcy - r - 4, rcx + r + 4, rcy + r + 4, fill="#06120B", outline="#00FF66", width=2)
		self._draw("oval", rcx - r // 2, rcy - r // 2, rcx + r // 2, rcy + r // 2, fill="", outline="#0A3D1F", width=1)
		self._draw("line", rcx - r, rcy, rcx + r, rcy, fill="#0A3D1F", width=1)
		self._draw("line", rcx, rcy - r, rcx, rcy + r, fill="#0A3D1F", width=1)

		sweep_rad = math.radians(self.world.radar_angle)
		self._draw("line", rcx, rcy, rcx + r * math.cos(sweep_rad), rcy + r * math.sin(sweep_rad), fill="#00FF66", width=1.5)

		def plot_blip(world_x, world_alt, color, size=3, diamond=False):
			dx = (world_x - plane.x) * inv_range
			dy = -(world_alt - plane.altitude) * inv_range
			dist_sq = dx * dx + dy * dy
			if dist_sq > 0.8836:
				scale = 0.94 / math.sqrt(dist_sq)
				dx *= scale
				dy *= scale
			bx = rcx + dx * r
			by = rcy + dy * r
			if diamond:
				s2 = size + 2
				self._draw("poly", bx, by - s2, bx + s2, by, bx, by + s2, bx - s2, by, fill=color, outline="white")
			else:
				self._draw("oval", bx - size, by - size, bx + size, by + size, fill=color, outline="")

		for target in weapons.targets:
			plot_blip(target.x, 0, "#55AA55", size=2)
		for sam in enemies.sams:
			plot_blip(sam.x, 0, "#FFD700", size=3)
		for slow in enemies.slow_enemies:
			plot_blip(slow.x, slow.alt, "#FF8C00", size=3)
		for jet in enemies.jets:
			plot_blip(jet.x, jet.alt, "#FF2222", size=3.5)
		for drone in enemies.space_drones:
			plot_blip(drone.x, drone.alt, "#C084FC", size=3.5)
		for sat in enemies.satellites:
			plot_blip(sat.x, sat.alt, "#38BDF8", size=3.5, diamond=True)
		if enemies.boss is not None:
			plot_blip(enemies.boss.x, enemies.boss.alt, "#FF00FF", size=4, diamond=True)
		for m in enemies.aa_missiles:
			plot_blip(m.x, m.alt, "#FFFFFF", size=3, diamond=True)
		if carrier is not None and abs(carrier["x"] - plane.x) <= max_range:
			plot_blip(carrier["x"], carrier["deck_alt"], "#00FFFF", size=4, diamond=True)
		if tanker is not None and math.hypot(tanker["x"] - plane.x, tanker["alt"] - plane.altitude) <= max_range:
			plot_blip(tanker["x"], tanker["alt"], "#00FF66", size=4, diamond=True)

		self._draw("poly", rcx + 5, rcy, rcx - 4, rcy - 3, rcx - 2, rcy, rcx - 4, rcy + 3, fill="#00FFFF", outline="")
		self._draw("text", rcx, rcy + r + 12, text="RADAR 2.4KM", fill="#00FF66", font=("Consolas", 8, "bold"))

	def draw_lock_reticle(self, target, camera_y_offset):
		if target is None:
			return
		tx = target.x
		t_alt = getattr(target, 'alt', 12.0)
		ty = self.alt_to_screen_y(t_alt, camera_y_offset)
		if -40 <= tx <= self.width + 40 and -40 <= ty <= self.height + 40:
			r = 26
			self._draw("poly", tx, ty - r, tx + r, ty, tx, ty + r, tx - r, ty, fill="", outline="#00FFFF", width=2)
			self._draw("text", tx, ty - r - 10, text="TGT LOCK", fill="#00FFFF", font=("Consolas", 9, "bold"))

	def draw_offscreen_missile_indicator(self, ax, ay, dist_meters):
		margin = 42
		ix = max(margin, min(self.width - margin, ax))
		iy = max(margin, min(self.height - margin, ay))
		angle_to_msl = math.degrees(math.atan2(ay - iy, ax - ix))
		rotated_arrow = self.rotate_points(ix, iy, [(16, 0), (-10, -11), (-4, 0), (-10, 11)], angle_to_msl)
		self._draw("poly", *rotated_arrow, fill="#FF1E1E", outline="#FFFF00", width=2)

		label_x = ix + 22 if ix < self.width // 2 else ix - 22
		anchor = "w" if ix < self.width // 2 else "e"
		bg_x1 = label_x - 4 if anchor == "w" else label_x - 86
		bg_x2 = label_x + 86 if anchor == "w" else label_x + 4
		self._draw("rect", bg_x1, iy - 12, bg_x2, iy + 12, fill="#1A0000", outline="#FF3333", width=1.5)
		self._draw("text", label_x, iy, anchor=anchor, text=f"MSL {int(dist_meters)}m", fill="#FFFF00", font=("Consolas", 10, "bold"))
	def render_menu(self, mission, pad_connected, touch=None):
		self._begin_frame()
		self._set_bg("#0B1320")
		self._update_stars(75)
		cx = self.width // 2
		if touch is not None:
			touch.draw_menu_overlay(self)

		self._draw("text", cx, 44, text="SKY FURY: INTERCEPTOR v1.0", fill="#00FF66", font=("Consolas", 28, "bold"))
		self._draw(
			"text", cx, 80,
			text=f"COIN BALANCE: {mission.coins} ₵   |   HIGH SCORE: {mission.high_score}   |   BEST WAVE: {mission.best_wave}",
			fill="#FFD700", font=("Consolas", 13, "bold")
		)

		tab_label = "[TAB] SWITCH TO HANGAR ROSTER" if mission.in_armory else "[TAB] OPEN ORDNANCE ARMORY STORE"
		self._draw("text", cx, 104, text=tab_label, fill="#FFA500" if mission.in_armory else "#00FFFF", font=("Consolas", 11, "bold"))
		panel_w = 680

		if mission.in_armory:
			self._draw("rect", cx - panel_w // 2, 122, cx + panel_w // 2, 435, fill="#111C2E", outline="#FFA500", width=2)
			cat_labels = {"vulcan": "VULCAN CANNON", "missile": "AIR-TO-AIR MISSILE", "bomb": "AIR-TO-GROUND BOMB"}
			cat_texts = [
				f"[{cat_labels[c_key]}]" if idx == mission.selected_weapon_cat_idx else f" {cat_labels[c_key]} "
				for idx, c_key in enumerate(mission.weapon_categories)
			]
			self._draw("text", cx, 142, text="  |  ".join(cat_texts), fill="#FFD700", font=("Consolas", 11, "bold"))
			self._draw("text", cx, 162, text="[A / D] Switch Category   •   [W / S] Select Ordnance", fill="#88AACC", font=("Consolas", 9))

			cat = mission.current_weapon_cat
			items = mission.weapon_lists[cat]
			sel_w_idx = mission.selected_weapon_idx[cat]

			for row, w_name in enumerate(items):
				w_stats = cfg.WEAPON_SHOP[cat][w_name]
				unlocked = mission.is_weapon_unlocked(cat, w_name)
				equipped = (mission.equipped_weapons[cat] == w_name)
				selected = (row == sel_w_idx)
				y_pos = 200 + row * 48

				if selected:
					outline_col = "#00FF66" if equipped else ("#00FFFF" if unlocked else "#FFD700")
					self._draw("rect", cx - panel_w // 2 + 16, y_pos - 19, cx + panel_w // 2 - 16, y_pos + 21, fill="#1B324B", outline=outline_col, width=2)

				prefix = "▶ " if selected else "  "
				if equipped:
					tag, tag_col = "[EQUIPPED]", "#00FF66"
				elif unlocked:
					tag, tag_col = "[UNLOCKED]", "#00FFFF"
				else:
					tag, tag_col = f"[BUY • {w_stats['cost']} ₵]", "#FFA500"

				name_col = ("#00FFFF" if unlocked else "#FFD700") if selected else ("#CCCCCC" if unlocked else "#888888")
				self._draw("text", cx - panel_w // 2 + 28, y_pos - 6, anchor="w", text=f"{prefix}{w_name}", fill=name_col, font=("Consolas", 11, "bold"))
				self._draw("text", cx + panel_w // 2 - 28, y_pos - 6, anchor="e", text=tag, fill=tag_col, font=("Consolas", 10, "bold"))
				self._draw("text", cx - panel_w // 2 + 48, y_pos + 10, anchor="w", text=w_stats["desc"], fill="#99B8D9", font=("Consolas", 9))

			self._draw("rect", cx - panel_w // 2, 448, cx + panel_w // 2, 514, fill="#111C2E", outline="#00FFFF", width=2)
			self._draw("text", cx, 464, text=f"ACTIVE LOADOUT FOR {mission.aircraft_name.upper()}", fill="#00FFFF", font=("Consolas", 10, "bold"))
			eq = mission.equipped_weapons
			self._draw("text", cx, 488, text=f"GUN: {eq['vulcan']}   |   MSL: {eq['missile']}   |   BOMB: {eq['bomb']}", fill="#FFFFFF", font=("Consolas", 9, "bold"))

			cur_w = mission.current_weapon_name
			if mission.equipped_weapons[cat] == cur_w:
				action_txt, action_col = f"{cur_w.upper()} IS CURRENTLY EQUIPPED", "#00FF66"
			elif mission.is_weapon_unlocked(cat, cur_w):
				action_txt, action_col = f"PRESS [ENTER] OR [SPACE] TO EQUIP {cur_w.upper()}", "#00FFFF"
			else:
				cost = cfg.WEAPON_SHOP[cat][cur_w]["cost"]
				action_txt, action_col = f"PRESS [ENTER] TO BUY & EQUIP {cur_w.upper()} ({cost} ₵)", "#FFD700"
		else:
			self._draw("rect", cx - panel_w // 2, 122, cx + panel_w // 2, 428, fill="#111C2E", outline="#00FF66", width=2)
			total_jets = len(mission.aircraft_names)
			sel_idx = mission.selected_aircraft_idx
			self._draw("text", cx, 140, text=f"HANGAR ROSTER ({sel_idx + 1}/{total_jets})  [W / S TO SCROLL]", fill="#00FFFF", font=("Consolas", 11, "bold"))

			start_idx = max(0, min(sel_idx - 2, total_jets - 5))
			end_idx = min(total_jets, start_idx + 5)

			for row, idx in enumerate(range(start_idx, end_idx)):
				name = mission.aircraft_names[idx]
				stats = cfg.AIRCRAFT_PRESETS[name]
				unlocked = mission.is_unlocked(name)
				y_pos = 176 + row * 50
				selected = (idx == sel_idx)
				if selected:
					self._draw("rect", cx - panel_w // 2 + 16, y_pos - 19, cx + panel_w // 2 - 16, y_pos + 21, fill="#1B324B", outline="#00FFFF" if unlocked else "#FFD700", width=2)

				prefix = "▶ " if selected else "  "
				tag = "[UNLOCKED]" if unlocked else f"[LOCKED • {stats['cost']} ₵]"
				name_col = ("#00FFFF" if unlocked else "#FFD700") if selected else ("#CCCCCC" if unlocked else "#888888")
				self._draw("text", cx - panel_w // 2 + 28, y_pos - 6, anchor="w", text=f"{prefix}{name}", fill=name_col, font=("Consolas", 12, "bold"))
				self._draw("text", cx + panel_w // 2 - 28, y_pos - 6, anchor="e", text=tag, fill="#00FF66" if unlocked else "#FFA500", font=("Consolas", 10, "bold"))
				self._draw("text", cx - panel_w // 2 + 48, y_pos + 11, anchor="w", text=f"{stats['role']} | HP: {stats['max_hp']} | Top: {int(140 + 100 * stats['speed_mult'])} kts", fill="#99B8D9", font=("Consolas", 9))

			if start_idx > 0:
				self._draw("text", cx + panel_w // 2 - 18, 140, text="▲", fill="#FFFF00", font=("Consolas", 11, "bold"))
			if end_idx < total_jets:
				self._draw("text", cx + panel_w // 2 - 18, 414, text="▼", fill="#FFFF00", font=("Consolas", 11, "bold"))

			self._draw("rect", cx - panel_w // 2, 442, cx + panel_w // 2, 514, fill="#111C2E", outline="#00FF66", width=2)
			self._draw("text", cx, 458, text="DIFFICULTY LEVEL  [A / D]", fill="#FFFF00", font=("Consolas", 11, "bold"))
			diff_display = [f"[{d_name.upper()}]" if idx == mission.selected_difficulty_idx else f" {d_name} " for idx, d_name in enumerate(mission.difficulty_names)]
			self._draw("text", cx, 488, text="    ".join(diff_display), fill="#00FF66", font=("Consolas", 14, "bold"))

			sel_name = mission.aircraft_name
			if mission.is_unlocked(sel_name):
				action_txt, action_col = "PRESS [ENTER] OR [SPACE] TO LAUNCH", "#FFFFFF"
			else:
				cost = cfg.AIRCRAFT_PRESETS[sel_name]["cost"]
				action_txt, action_col = f"PRESS [ENTER] TO UNLOCK {sel_name.upper()} ({cost} ₵)", "#FFD700"

		self._draw("text", cx, 545, text=action_txt, fill=action_col, font=("Consolas", 16, "bold"))
		if mission.menu_notice_timer > 0 and mission.menu_notice:
			self._draw("text", cx, 576, text=mission.menu_notice, fill="#FF6666" if "NEED" in mission.menu_notice else "#00FF66", font=("Consolas", 12, "bold"))
		else:
			if touch and touch.active:
				pad_txt = "TOUCH CONTROLS: ACTIVE  |  TAP BUTTONS OR [F2] TO TOGGLE"
			elif pad_connected:
				pad_txt = "GAMEPAD: CONNECTED  |  CLICK [TOUCH UI] OR [F2]"
			else:
				pad_txt = "KEYBOARD + TOUCH + GAMEPAD  |  [F1] +10K ₵  |  [F2] TOUCH UI"
			self._draw("text", cx, 576, text=pad_txt, fill="#00FFFF", font=("Consolas", 10, "bold"))

		self._end_frame()
	def draw_hud(self, plane, weapons, enemies, mission, carrier=None, tanker=None):
		self._draw("stipple_rect", 15, 15, 315, 315, fill="#0A0F14", stipple="gray50", outline="#00FF66")
		gear_status = "DOWN" if plane.gear_progress >= 0.99 else ("UP" if plane.gear_progress <= 0.01 else "MOVING")
		zone = "SPACE" if plane.altitude >= cfg.SPACE_ALT - 200 else ("STRATOSPHERE" if plane.altitude >= cfg.STRATOSPHERE_ALT else "TROPOSPHERE")
		flare_status = "READY (4x)" if plane.flare_cooldown <= 0 else f"RELOAD ({plane.flare_cooldown:.1f}s)"
		lock_status = "LOCKED [X/O/Num9]" if weapons.locked_target is not None else "SCANNING"
		hull_state = "NOMINAL" if plane.hp_ratio >= 0.65 else ("DAMAGED" if plane.hp_ratio >= 0.35 else "CRITICAL!")
		sp_status = "READY!" if weapons.special_cooldown <= 0 else f"{weapons.special_cooldown:.1f}s"

		hud_text = (
			f"AIRCRAFT : {plane.preset_name} [{mission.difficulty_name}]\n"
			f"GUN/MSL  : {weapons.equipped_vulcan[:13]} | {weapons.equipped_missile[:13]}\n"
			f"ORDNANCE : {weapons.equipped_bomb}\n"
			f"{mission.get_objective_text()}\n"
			f"WEATHER  : {mission.weather}\n"
			f"SCORE    : {weapons.score} (BEST: {mission.high_score})\n"
			f"COINS    : {mission.coins} ₵\n"
			f"ARMOR HP : {int(plane.hp)}/{plane.max_hp} [{hull_state}]\n"
			f"SPCL     : {plane.special_type} [{sp_status}] | STEALTH: {int(plane.stealth * 100)}%\n"
			f"THROTTLE : {int(plane.throttle)}% | {int(plane.speed)} kts\n"
			f"ALTITUDE : {int(plane.altitude)} m [{zone}]\n"
			f"PITCH    : {int(plane.pitch)}° | G-LOAD: {plane.g_force:.1f}G\n"
			f"GEAR     : {gear_status} | FLARE: {flare_status}\n"
			f"RADAR    : {lock_status}"
		)
		self._draw("text", 25, 25, anchor="nw", text=hud_text, fill="#00FF66", font=("Consolas", 10, "bold"))

		self._draw(
			"text", self.width - 20, 20, anchor="ne",
			text=(
				"FLIGHT & COMBAT CONTROLS:\n"
				"[W/S | I/K | Num 8/5] Pitch\n"
				"[D/A | L/J | Num 6/4] Throttle\n"
				"[Space | H/U | Num 0] Vulcan Gun\n"
				"[X/Q | O/Y | Num 9] Homing Missile\n"
				"[C/B | N/M | Num 3] Drop Bomb\n"
				"[E/R | P/; | Num 7] Special Weapon\n"
				"[F | ,// | Num 1] 4x Flares\n"
				"[G/T | . | Num .] Landing Gear\n"
				"[F10] Mute | [F11] Fullscreen | [H] Hangar"
			),
			fill="#00FF66", font=("Consolas", 9, "bold"), justify="right"
		)

		cx = self.width // 2
		if mission.wave_banner_timer > 0 and not plane.crashed:
			self._draw("text", cx, 100, text=mission.banner_title, fill="#FFFF00", font=("Consolas", 15, "bold"))
			self._draw("text", cx, 122, text=mission.banner_subtitle, fill="#00FFFF", font=("Consolas", 11, "bold"))
		elif not plane.crashed:
			tut = mission.get_tutorial_prompt()
			if tut:
				self._draw("text", cx, 100, text=tut[0], fill="#00FF66", font=("Consolas", 13, "bold"))
				self._draw("text", cx, 120, text=tut[1], fill="#E2E8F0", font=("Consolas", 10, "bold"))

		if enemies.aa_missiles and not plane.crashed:
			closest = min(math.hypot(m.x - plane.x, m.alt - plane.altitude) for m in enemies.aa_missiles)
			flash = int(closest) % 40 < 24
			self._draw("stipple_rect", cx - 275, 26, cx + 275, 68, fill="#660000" if flash else "#220000", stipple="gray50", outline="#FFFF00" if flash else "#FF3333", width=3)
			self._draw("text", cx, 47, text=f"⚠ MISSILE INBOUND ({int(closest)}m)! DEPLOY FLARES [F / Num1] ⚠", fill="#FFFF00" if flash else "#FF4444", font=("Consolas", 14, "bold"))
		elif carrier is not None and not plane.crashed and 160.0 < (carrier["x"] - plane.x) < 2400.0 and not carrier["serviced"]:
			self._draw("stipple_rect", cx - 310, 26, cx + 310, 68, fill="#082436", stipple="gray50", outline="#00FFFF", width=2)
			self._draw("text", cx, 47, text=f"⚓ CARRIER AHEAD ({int(carrier['x'] - plane.x)}m) — DEPLOY GEAR [G / .] & SLOW TO LAND ⚓", fill="#00FFFF", font=("Consolas", 12, "bold"))
		elif tanker is not None and not plane.crashed and 140.0 < (tanker["x"] - plane.x) < 2200.0 and not tanker["serviced"]:
			self._draw("stipple_rect", cx - 315, 26, cx + 315, 68, fill="#06281E", stipple="gray50", outline="#00FF66", width=2)
			self._draw("text", cx, 47, text=f"⛽ KC-135 TANKER AHEAD ({int(tanker['x'] - plane.x)}m, ALT {int(tanker['alt'])}m) — FLY INTO DROGUE ⛽", fill="#00FF66", font=("Consolas", 12, "bold"))

		if plane.crashed:
			self._draw(
				"text", cx, self.height // 2,
				text=f"AIRCRAFT DESTROYED!\n{plane.crash_reason}\nREACHED WAVE {mission.wave} | SCORE: {weapons.score} | COINS: {mission.coins} ₵\nPress [R / Enter] to Retry or [H / Esc] for Hangar",
				fill="#FF3333", font=("Consolas", 20, "bold"), justify="center"
			)
		elif plane.altitude < 120 and plane.vertical_speed < -5 and not plane.gear_down:
			self._draw("text", cx, 155, text="PULL UP / DEPLOY LANDING GEAR [G / .]!", fill="#FF3333", font=("Consolas", 15, "bold"))

		self.draw_cockpit_radar(plane, weapons, enemies, carrier, tanker)
	def render(self, plane, weapons, enemies, mission, carrier=None, tanker=None, touch=None):
		self._begin_frame()
		weather = mission.weather
		self.draw_sky_atmosphere(plane.altitude, weather, weapons.nuke_flash_timer)

		star_visibility = 1.0 if weather == "NIGHT RAID" else (min(1.0, (plane.altitude - cfg.STAR_FADE_START) / 1500.0) if plane.altitude > cfg.STAR_FADE_START else 0.0)
		self._update_stars(int(len(self.world.stars) * star_visibility))

		if plane.altitude > 1750.0:
			aurora_alpha = min(1.0, (plane.altitude - 1750.0) / 700.0)
			wave_shift = self.world.scroll_x * 0.08
			for band in range(3):
				base_y = 75 + band * 48
				pts = [c for sx in range(0, self.width + 120, 120) for c in (sx, base_y + math.sin((sx + wave_shift) * 0.008 + band * 1.4) * 28)]
				self._draw("line", *pts, fill="#00FF99" if band != 1 else "#A855F7", width=int(6 * aurora_alpha) + 2, smooth=True)

		if weather == "THUNDERSTORM" and plane.altitude < cfg.STRATOSPHERE_ALT:
			for rx, ry in self.world.raindrops:
				self._draw("line", rx, ry, rx - 9, ry + 18, fill="#7FA6C9", width=1)
		elif plane.speed > 170 and plane.altitude < cfg.SPACE_ALT - 200:
			streak_col = "#A0C8E8" if plane.altitude < cfg.STRATOSPHERE_ALT else "#4A6B8C"
			for ws in self.world.wind_streaks:
				self._draw("line", ws.x, ws.y, ws.x + ws.length, ws.y, fill=streak_col, width=1)

		camera_y_offset = max(0, plane.altitude - (self.height * 0.35))
		plane_x = plane.x + self.world.shake_x
		plane_y = max(120, min(self.height - self.ground_height - 15, self.alt_to_screen_y(plane.altitude, camera_y_offset)))

		if plane.altitude < cfg.STRATOSPHERE_ALT + 200:
			for cloud in self.world.clouds:
				screen_y = cloud.y + camera_y_offset + self.world.shake_y
				if -90 < screen_y < self.height:
					self.draw_cloud(cloud.x + self.world.shake_x, screen_y, cloud.size, weather)
		ground_y = self.height - self.ground_height + camera_y_offset + self.world.shake_y
		if ground_y < self.height + 240:
			far_span = 260 * len(self.world.far_mountains)
			far_scroll = (self.world.scroll_x * 0.12) % far_span
			far_col = "#475569" if weather == "THUNDERSTORM" else ("#1E293B" if weather == "NIGHT RAID" else ("#7C2D12" if weather == "GOLDEN SUNSET" else "#6488A6"))
			for base_x, peak_h in self.world.far_mountains:
				mx = base_x - far_scroll + (far_span if base_x - far_scroll < -300 else 0)
				if mx < self.width + 300:
					self._draw("poly", mx - 220, ground_y, mx, ground_y - peak_h, mx + 220, ground_y, fill=far_col, outline="")
					if peak_h > 145:
						self._draw("poly", mx - 54, ground_y - peak_h + 38, mx, ground_y - peak_h, mx + 54, ground_y - peak_h + 38, fill="#E2E8F0", outline="")

			mid_span = 190 * len(self.world.mid_mountains)
			mid_scroll = (self.world.scroll_x * 0.28) % mid_span
			mid_col = "#1E3A2F" if weather in ("NIGHT RAID", "THUNDERSTORM") else "#2D5A4C"
			for base_x, peak_h in self.world.mid_mountains:
				mx = base_x - mid_scroll + (mid_span if base_x - mid_scroll < -240 else 0)
				if mx < self.width + 240:
					self._draw("poly", mx - 150, ground_y, mx, ground_y - peak_h, mx + 150, ground_y, fill=mid_col, outline="")

		if ground_y < self.height:
			self._draw("rect", 0, ground_y, self.width, self.height, fill="#1E5631", outline="")
			self._draw("rect", 0, ground_y + 26, self.width, ground_y + 48, fill="#164225", outline="")
			self._draw("rect", 0, ground_y + 48, self.width, self.height, fill="#0F2E1A", outline="")
			self._draw("rect", 0, ground_y, self.width, ground_y + 24, fill="#1F242B", outline="#0B0E11")
			for sx in range(int(-(self.world.scroll_x % 90)), self.width, 90):
				self._draw("rect", sx, ground_y + 10, sx + 45, ground_y + 14, fill="#E2E8F0", outline="")
				self._draw("oval", sx, ground_y + 1, sx + 4, ground_y + 5, fill="#FACC15", outline="")

			tree_span = 95 * len(self.world.trees)
			tree_scroll = self.world.scroll_x % tree_span
			for base_x, th in self.world.trees:
				tx = base_x - tree_scroll + (tree_span if base_x - tree_scroll < -40 else 0)
				if tx < self.width + 40:
					self._draw("rect", tx - 2, ground_y - 4, tx + 2, ground_y, fill="#451A03", outline="")
					self._draw("poly", tx - 9, ground_y - 4, tx, ground_y - th, tx + 9, ground_y - 4, fill="#14532D", outline="#052E16")
			for target in weapons.targets:
				if -50 < target.x < self.width + 50:
					self._draw("poly", target.x - 24, ground_y, target.x - 18, ground_y - 16, target.x + 18, ground_y - 16, target.x + 24, ground_y, fill="#57534E", outline="#1C1917")
					self._draw("rect", target.x - 12, ground_y - 12, target.x + 12, ground_y, fill="#991B1B", outline="#450A0A")
					self._draw("arc", target.x - 8, ground_y - 26, target.x + 8, ground_y - 12, start=0, extent=180, fill="#CBD5E1", outline="#334155")

			for sam in enemies.sams:
				if -50 < sam.x < self.width + 50:
					self._draw("rect", sam.x - 22, ground_y - 12, sam.x + 22, ground_y, fill="#364018", outline="#0F172A")
					self._draw("line", sam.x - 6, ground_y - 12, sam.x - 18, ground_y - 28, fill="#EAB308", width=4)
					self._draw("line", sam.x + 6, ground_y - 12, sam.x - 6, ground_y - 28, fill="#EAB308", width=4)
					if sam.lock_timer > 0 and not plane.crashed:
						self._draw("line", sam.x - 12, ground_y - 24, plane_x, plane_y, fill="#EF4444", width=1.5, dash=(6, 4))
						self._draw("oval", sam.x - 16, ground_y - 28, sam.x - 8, ground_y - 20, fill="#DC2626", outline="#FACC15")

			if carrier is not None:
				self.draw_aircraft_carrier(carrier, ground_y)

		for s in weapons.smoke:
			sy = self.alt_to_screen_y(s.alt, camera_y_offset)
			if -30 <= s.x <= self.width + 30 and -30 <= sy <= self.height + 30:
				fade = s.age / s.max_age
				color = ("#80FFFF" if fade < 0.35 else ("#B0C4DE" if fade < 0.7 else "#778899")) if s.tint == "cyan" else (("#FF4500" if fade < 0.4 else ("#FFA500" if fade < 0.7 else "#333333")) if s.tint == "fire" else (("#444444" if fade < 0.5 else "#262626") if s.tint == "dark" else ("#F0F8FF" if fade < 0.4 else ("#B8C4D0" if fade < 0.75 else "#788896"))))
				self._draw("oval", s.x - s.radius, sy - s.radius, s.x + s.radius, sy + s.radius, fill=color, outline="")

		for jet in enemies.jets:
			jy = self.alt_to_screen_y(jet.alt, camera_y_offset)
			if -60 < jet.x < self.width + 60 and -50 < jy < self.height:
				self.draw_enemy_jet(jet.x, jy)
		for met in enemies.meteors:
			my = self.alt_to_screen_y(met.alt, camera_y_offset)
			if -80 < met.x < self.width + 80 and -80 < my < self.height + 80:
				self._draw("line", met.x + 28, my - 12, met.x, my, fill="#FF6600", width=int(met.size))
				self._draw("oval", met.x - met.size, my - met.size, met.x + met.size, my + met.size, fill="#FDE047", outline="#FF4500")
		for sat in enemies.satellites:
			sy = self.alt_to_screen_y(sat.alt, camera_y_offset)
			if -80 < sat.x < self.width + 80 and -80 < sy < self.height + 80:
				self.draw_orbital_satellite(sat, sat.x, sy)
		for drone in enemies.space_drones:
			dy = self.alt_to_screen_y(drone.alt, camera_y_offset)
			if -80 < drone.x < self.width + 80 and -80 < dy < self.height + 80:
				self.draw_space_drone(drone.x, dy)
		for slow in enemies.slow_enemies:
			sy = self.alt_to_screen_y(slow.alt, camera_y_offset)
			if -70 < slow.x < self.width + 70 and -50 < sy < self.height:
				self.draw_slow_gunship(slow.x, sy)
		if enemies.boss is not None:
			by = self.alt_to_screen_y(enemies.boss.alt, camera_y_offset)
			if -140 < enemies.boss.x < self.width + 140:
				self.draw_boss_fortress(enemies.boss, enemies.boss.x, by)
		if tanker is not None:
			self.draw_refueling_tanker(tanker, plane, camera_y_offset)

		self.draw_lock_reticle(weapons.locked_target, camera_y_offset)
		self.draw_fighter_jet(plane, plane_x, plane_y)

		if weapons.laser_timer > 0 and not plane.crashed:
			rad = math.radians(-plane.pitch)
			lx1, ly1 = plane_x + 50 * math.cos(rad), plane_y + 50 * math.sin(rad)
			lx2, ly2 = lx1 + 1600 * math.cos(rad), ly1 + 1600 * math.sin(rad)
			self._draw("line", lx1, ly1, lx2, ly2, fill="#00FFFF", width=11)
			self._draw("line", lx1, ly1, lx2, ly2, fill="#FFFFFF", width=4)

		for f in plane.flares:
			fy = self.alt_to_screen_y(f.alt, camera_y_offset)
			self._draw("oval", f.x - 11, fy - 11, f.x + 11, fy + 11, fill="#FF8C00", outline="")
			self._draw("oval", f.x - 7, fy - 7, f.x + 7, fy + 7, fill="#FFFF00", outline="")
			self._draw("oval", f.x - 4, fy - 4, f.x + 4, fy + 4, fill="#FFFFFF", outline="")
		for b in weapons.bullets:
			by = self.alt_to_screen_y(b.alt, camera_y_offset)
			b_angle = math.atan2(-b.vy, b.vx)
			streak_len = 24 if b.heavy else 16
			self._draw("line", b.x - streak_len * math.cos(b_angle), by - streak_len * math.sin(b_angle), b.x, by, fill=b.color, width=4.0 if b.heavy else 2.5)
		for bomb in weapons.bombs:
			by = self.alt_to_screen_y(bomb.alt, camera_y_offset)
			self._draw("oval", bomb.x - 8, by - 4, bomb.x + 8, by + 4, fill="#FFD700" if bomb.bomb_type == "B61 Tactical Nuke" else "#222222", outline="#FF4500" if bomb.bomb_type == "B61 Tactical Nuke" else "#CCCCCC", width=1.5)
		for m in weapons.missiles:
			my = self.alt_to_screen_y(m.alt, camera_y_offset)
			rad = math.radians(-m.angle)
			tx, ty = m.x - 16 * math.cos(rad), my - 16 * math.sin(rad)
			self._draw("line", tx, ty, m.x, my, fill=m.color, width=3)
			self._draw("oval", tx - 3.5, ty - 3.5, tx + 3.5, ty + 3.5, fill="#FF4500", outline="")
		for m in enemies.aa_missiles:
			ay = self.alt_to_screen_y(m.alt, camera_y_offset)
			if 0 <= m.x <= self.width and 0 <= ay <= self.height:
				rad = math.radians(-m.angle)
				tx, ty = m.x - 16 * math.cos(rad), ay - 16 * math.sin(rad)
				self._draw("line", tx, ty, m.x, ay, fill="#FF2222", width=3.5)
				self._draw("oval", tx - 4, ty - 4, tx + 4, ty + 4, fill="#FFFF00", outline="#FF4500")
			else:
				self.draw_offscreen_missile_indicator(m.x, ay, math.hypot(m.x - plane.x, m.alt - plane.altitude))
		for exp in weapons.explosions:
			self.draw_explosion(exp.x, self.alt_to_screen_y(exp.alt, camera_y_offset), exp)

		if weapons.nuke_flash_timer > 0:
			flash_col = "#FFFFFF" if weapons.nuke_flash_timer > 0.14 else "#FDE047"
			self._draw("rect", 0, 0, self.width, self.height, fill=flash_col, outline="")

		self.draw_hud(plane, weapons, enemies, mission, carrier, tanker)
		if touch is not None:
			touch.draw(self, plane.crashed)
		self._end_frame()

