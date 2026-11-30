import json
import os
import sys
import config as cfg

IS_WEB = (sys.platform == "emscripten")
BASE_DIR = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
SAVE_FILE = os.path.join(BASE_DIR, "highscore.json")
STORAGE_KEY = "sky_fury_interceptor_save_v1"

TUTORIAL_STEPS = (
	("STEP 1/5: ENGINE THROTTLE", "Hold [D / Right] or drag Stick RIGHT to power up above 65%"),
	("STEP 2/5: TAKEOFF & CLIMB", "Hold [W / Up] or drag Stick UP to climb past 140m altitude"),
	("STEP 3/5: VULCAN CANNON", "Hold [SPACE] or tap [GUN] to fire your rotary cannon"),
	("STEP 4/5: HOMING MISSILE", "Press [X / Q] or tap [MSL] to launch a locked missile"),
	("STEP 5/5: COUNTERMEASURES", "Press [F] or tap [FLARE] to deploy 4x heat-seeking flares"),
)


class MissionManager:
	def __init__(self):
		self.aircraft_names = list(cfg.AIRCRAFT_PRESETS.keys())
		self.difficulty_names = list(cfg.DIFFICULTY_PRESETS.keys())
		self.weapon_categories = ["vulcan", "missile", "bomb"]
		self.weapon_lists = {cat: list(cfg.WEAPON_SHOP[cat].keys()) for cat in self.weapon_categories}

		self.selected_aircraft_idx = 0
		self.selected_difficulty_idx = 1
		self.in_armory = False
		self.selected_weapon_cat_idx = 0
		self.selected_weapon_idx = {"vulcan": 0, "missile": 0, "bomb": 0}

		self.high_score = 0
		self.best_wave = 1
		self.coins = 0
		self.tutorial_done = False
		self.tutorial_active = False
		self.tutorial_step = 0
		self.tutorial_timer = 0.0

		self.unlocked_aircraft = ["F-16 Viper"]
		self.unlocked_weapons = {"vulcan": ["Standard 20mm"], "missile": ["AIM-9 Sidewinder"], "bomb": ["Mk-82 Iron Bomb"]}
		self.equipped_weapons = {"vulcan": "Standard 20mm", "missile": "AIM-9 Sidewinder", "bomb": "Mk-82 Iron Bomb"}

		self.menu_notice = ""
		self.menu_notice_timer = 0.0
		self.load_progress()
		self.reset()

	def _safe_int(self, val, default, min_val=0, max_val=10**9):
		if isinstance(val, bool) or not isinstance(val, (int, float)):
			return default
		return max(min_val, min(max_val, int(val)))

	def _apply_save_dict(self, data):
		if not isinstance(data, dict):
			return
		self.high_score = self._safe_int(data.get("high_score"), 0, 0)
		self.best_wave = self._safe_int(data.get("best_wave"), 1, 1, 9999)
		self.coins = self._safe_int(data.get("coins"), 0, 0)
		self.tutorial_done = bool(data.get("tutorial_done", False))

		saved_jets = data.get("unlocked_aircraft")
		if isinstance(saved_jets, list):
			valid_jets = [j for j in saved_jets if isinstance(j, str) and j in cfg.AIRCRAFT_PRESETS]
			if "F-16 Viper" not in valid_jets:
				valid_jets.insert(0, "F-16 Viper")
			self.unlocked_aircraft = list(dict.fromkeys(valid_jets))

		defaults = {"vulcan": "Standard 20mm", "missile": "AIM-9 Sidewinder", "bomb": "Mk-82 Iron Bomb"}
		saved_weps = data.get("unlocked_weapons")
		if isinstance(saved_weps, dict):
			for cat in self.weapon_categories:
				raw_list = saved_weps.get(cat)
				if isinstance(raw_list, list):
					valid_w = [w for w in raw_list if isinstance(w, str) and w in cfg.WEAPON_SHOP[cat]]
					if defaults[cat] not in valid_w:
						valid_w.insert(0, defaults[cat])
					self.unlocked_weapons[cat] = list(dict.fromkeys(valid_w))

		saved_eq = data.get("equipped_weapons")
		if isinstance(saved_eq, dict):
			for cat in self.weapon_categories:
				eq_name = saved_eq.get(cat)
				if isinstance(eq_name, str) and eq_name in self.unlocked_weapons[cat]:
					self.equipped_weapons[cat] = eq_name

	def load_progress(self):
		if IS_WEB:
			try:
				import platform
				raw = platform.window.localStorage.getItem(STORAGE_KEY)
				if raw:
					self._apply_save_dict(json.loads(raw))
			except Exception:
				pass
			return
		if not os.path.exists(SAVE_FILE):
			return
		try:
			with open(SAVE_FILE, "r", encoding="utf-8") as f:
				self._apply_save_dict(json.load(f))
		except (OSError, ValueError, TypeError):
			self.save_progress()
	def save_progress(self):
		payload = json.dumps({
			"high_score": self.high_score,
			"best_wave": self.best_wave,
			"coins": self.coins,
			"tutorial_done": self.tutorial_done,
			"unlocked_aircraft": self.unlocked_aircraft,
			"unlocked_weapons": self.unlocked_weapons,
			"equipped_weapons": self.equipped_weapons
		}, indent=2)
		if IS_WEB:
			try:
				import platform
				platform.window.localStorage.setItem(STORAGE_KEY, payload)
			except Exception:
				pass
			return
		tmp_file = f"{SAVE_FILE}.tmp"
		try:
			with open(tmp_file, "w", encoding="utf-8") as f:
				f.write(payload)
			os.replace(tmp_file, SAVE_FILE)
		except OSError:
			pass

	@property
	def aircraft_name(self):
		return self.aircraft_names[self.selected_aircraft_idx]

	@property
	def difficulty_name(self):
		return self.difficulty_names[self.selected_difficulty_idx]

	@property
	def difficulty_stats(self):
		return cfg.DIFFICULTY_PRESETS[self.difficulty_name]

	@property
	def current_weapon_cat(self):
		return self.weapon_categories[self.selected_weapon_cat_idx]

	@property
	def current_weapon_name(self):
		cat = self.current_weapon_cat
		return self.weapon_lists[cat][self.selected_weapon_idx[cat]]

	def is_unlocked(self, name):
		return name in self.unlocked_aircraft or cfg.AIRCRAFT_PRESETS[name]["cost"] == 0

	def is_weapon_unlocked(self, cat, name):
		return name in self.unlocked_weapons[cat] or cfg.WEAPON_SHOP[cat][name]["cost"] == 0

	def try_unlock_selected(self):
		name = self.aircraft_name
		if self.is_unlocked(name):
			return "already"
		cost = cfg.AIRCRAFT_PRESETS[name]["cost"]
		if self.coins >= cost:
			self.coins -= cost
			self.unlocked_aircraft.append(name)
			self.save_progress()
			self.menu_notice = f"UNLOCKED {name.upper()}!"
			self.menu_notice_timer = 2.5
			return "unlocked"
		self.menu_notice = f"NEED {cost - self.coins} MORE COINS TO UNLOCK {name.upper()}!"
		self.menu_notice_timer = 2.5
		return "insufficient"

	def try_buy_or_equip_weapon(self):
		cat = self.current_weapon_cat
		name = self.current_weapon_name
		if self.is_weapon_unlocked(cat, name):
			self.equipped_weapons[cat] = name
			self.save_progress()
			self.menu_notice = f"EQUIPPED {name.upper()}!"
			self.menu_notice_timer = 2.0
			return "equipped"
		cost = cfg.WEAPON_SHOP[cat][name]["cost"]
		if self.coins >= cost:
			self.coins -= cost
			self.unlocked_weapons[cat].append(name)
			self.equipped_weapons[cat] = name
			self.save_progress()
			self.menu_notice = f"PURCHASED & EQUIPPED {name.upper()}!"
			self.menu_notice_timer = 2.5
			return "unlocked"
		self.menu_notice = f"NEED {cost - self.coins} MORE COINS FOR {name.upper()}!"
		self.menu_notice_timer = 2.5
		return "insufficient"

	def add_cheat_coins(self, amount=10000):
		self.coins += amount
		self.save_progress()
		self.menu_notice = f"DEV CHEAT: +{amount} COINS ADDED!"
		self.menu_notice_timer = 2.5

	def cycle_aircraft(self, delta):
		self.selected_aircraft_idx = (self.selected_aircraft_idx + delta) % len(self.aircraft_names)

	def cycle_difficulty(self, delta):
		self.selected_difficulty_idx = (self.selected_difficulty_idx + delta) % len(self.difficulty_names)

	def cycle_weapon_cat(self, delta):
		self.selected_weapon_cat_idx = (self.selected_weapon_cat_idx + delta) % len(self.weapon_categories)

	def cycle_weapon_item(self, delta):
		cat = self.current_weapon_cat
		items = self.weapon_lists[cat]
		self.selected_weapon_idx[cat] = (self.selected_weapon_idx[cat] + delta) % len(items)

	def start_tutorial(self):
		self.tutorial_active = True
		self.tutorial_step = 0
		self.tutorial_timer = 60.0

	def get_tutorial_prompt(self):
		if not self.tutorial_active or self.tutorial_step >= len(TUTORIAL_STEPS):
			return None
		title, desc = TUTORIAL_STEPS[self.tutorial_step]
		return f"{title} ({int(self.tutorial_timer)}s)", f"{desc}  |  [F3] Skip"

	def reset(self):
		self.wave = 1
		self.last_score = 0
		self.weather_modes = ["CLEAR DAY", "GOLDEN SUNSET", "NIGHT RAID", "THUNDERSTORM"]
		self.weather = "CLEAR DAY"
		self.wave_banner_timer = 0.0
		self.banner_title = ""
		self.banner_subtitle = ""
		if not self.tutorial_done:
			self.start_tutorial()
		else:
			self.tutorial_active = False
		self.setup_wave(1)

	def setup_wave(self, wave_num):
		self.wave = wave_num
		self.is_boss_wave = (wave_num % 3 == 0)
		self.weather = self.weather_modes[(wave_num - 1) % len(self.weather_modes)]
		self.req_ground = 2 + (wave_num // 2) if not self.is_boss_wave else 0
		self.req_air = 2 + wave_num if not self.is_boss_wave else 0
		self.req_boss = 1 if self.is_boss_wave else 0
		self.kills_ground = 0
		self.kills_air = 0
		self.kills_boss = 0
		if self.is_boss_wave:
			self.banner_title = f"⚠ WAVE {wave_num}: BOSS [{self.weather}] ⚠"
			self.banner_subtitle = "DESTROY THE SKY FORTRESS COMMAND SHIP!"
		else:
			self.banner_title = f"WAVE {wave_num}: {self.weather}"
			self.banner_subtitle = f"DESTROY {self.req_air} AIRCRAFT & {self.req_ground} GROUND TARGETS"
		self.wave_banner_timer = 3.2

	def record_kill(self, category):
		if category == "ground":
			self.kills_ground += 1
		elif category == "air":
			self.kills_air += 1
		elif category == "boss":
			self.kills_boss += 1

	def is_wave_complete(self):
		if self.is_boss_wave:
			return self.kills_boss >= self.req_boss
		return self.kills_ground >= self.req_ground and self.kills_air >= self.req_air

	def get_objective_text(self):
		if self.is_boss_wave:
			return f"OBJ [WAVE {self.wave} BOSS]: SKY FORTRESS {self.kills_boss}/{self.req_boss}"
		return f"OBJ [WAVE {self.wave}]: AIR {self.kills_air}/{self.req_air} | GND {self.kills_ground}/{self.req_ground}"

	def _update_tutorial(self, plane, weapons, dt):
		if not self.tutorial_active:
			return False
		self.tutorial_timer -= dt
		if self.tutorial_timer <= 0:
			self.tutorial_active = False
			self.tutorial_done = True
			self.save_progress()
			return False
		done_step = (
			(self.tutorial_step == 0 and plane.throttle >= 65.0) or
			(self.tutorial_step == 1 and plane.altitude >= 140.0) or
			(self.tutorial_step == 2 and len(weapons.bullets) > 0) or
			(self.tutorial_step == 3 and len(weapons.missiles) > 0) or
			(self.tutorial_step == 4 and len(plane.flares) > 0)
		)
		if done_step:
			self.tutorial_step += 1
			if self.tutorial_step >= len(TUTORIAL_STEPS):
				self.tutorial_active = False
				self.tutorial_done = True
				self.coins += 500
				self.save_progress()
				self.banner_title = "★ FLIGHT SCHOOL COMPLETE! (+500 ₵) ★"
				self.banner_subtitle = "ALL SYSTEMS MASTERED — CLEAR THE SKIES!"
				self.wave_banner_timer = 3.5
			return True
		return False

	def update(self, plane, current_score, dt, weapons=None):
		if current_score > self.last_score:
			self.coins += current_score - self.last_score
			self.last_score = current_score
			if current_score > self.high_score:
				self.high_score = current_score
			self.save_progress()
		if self.wave_banner_timer > 0:
			self.wave_banner_timer = max(0.0, self.wave_banner_timer - dt)
		if weapons is not None and self._update_tutorial(plane, weapons, dt):
			return "tutorial_step"
		if not plane.crashed and self.is_wave_complete():
			next_wave = self.wave + 1
			if next_wave > self.best_wave:
				self.best_wave = next_wave
			self.save_progress()
			plane.hp = min(plane.max_hp, plane.hp + cfg.WAVE_REPAIR_BONUS)
			self.setup_wave(next_wave)
			return True
		return False
