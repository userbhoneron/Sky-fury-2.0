import asyncio
import sys
import time
import pygame
import config as cfg
from aircraft import Aircraft
from weapons import WeaponSystem
from enemies import EnemySystem
from mission import MissionManager
from renderer import GameRenderer
from world_state import WorldEnvironment
from gamepad import GamepadController
from sound_fx import SoundFX
from touch_controls import TouchController

IS_WEB = (sys.platform == "emscripten")

NAV_UP_KEYS = ('w', 'up', 'i', 'kp_8', 'kp_up')
NAV_DOWN_KEYS = ('s', 'down', 'k', 'kp_5', 'kp_2', 'kp_down', 'kp_begin')
NAV_LEFT_KEYS = ('a', 'left', 'j', 'kp_4', 'kp_left')
NAV_RIGHT_KEYS = ('d', 'right', 'l', 'kp_6', 'kp_right')
CONFIRM_KEYS = ('return', 'kp_enter', 'space', 'kp_0', 'kp_insert')

GEAR_KEYS = ('g', 't', 'period', 'kp_decimal', 'kp_delete')
FLARE_KEYS = ('f', 'shift_l', 'shift_r', 'comma', 'slash', 'kp_1', 'kp_end')
MISSILE_KEYS = ('x', 'q', 'o', 'y', 'kp_9', 'kp_prior')
SPECIAL_KEYS = ('e', 'r', 'p', 'semicolon', 'kp_7', 'kp_home')
BOMB_KEYS = ('c', 'b', 'n', 'm', 'kp_3', 'kp_next')
GUN_KEYS = ('space', 'z', 'h', 'u', 'kp_0', 'kp_insert')

PYGAME_KEY_MAP = {
	pygame.K_F1: 'f1', pygame.K_F2: 'f2', pygame.K_F3: 'f3', pygame.K_F10: 'f10', pygame.K_F11: 'f11',
	pygame.K_w: 'w', pygame.K_a: 'a', pygame.K_s: 's', pygame.K_d: 'd',
	pygame.K_i: 'i', pygame.K_j: 'j', pygame.K_k: 'k', pygame.K_l: 'l',
	pygame.K_g: 'g', pygame.K_t: 't', pygame.K_f: 'f',
	pygame.K_x: 'x', pygame.K_q: 'q', pygame.K_o: 'o', pygame.K_y: 'y',
	pygame.K_e: 'e', pygame.K_r: 'r', pygame.K_p: 'p',
	pygame.K_c: 'c', pygame.K_b: 'b', pygame.K_n: 'n', pygame.K_m: 'm',
	pygame.K_z: 'z', pygame.K_h: 'h', pygame.K_u: 'u',
	pygame.K_UP: 'up', pygame.K_DOWN: 'down', pygame.K_LEFT: 'left', pygame.K_RIGHT: 'right',
	pygame.K_RETURN: 'return', pygame.K_KP_ENTER: 'kp_enter',
	pygame.K_SPACE: 'space', pygame.K_TAB: 'tab', pygame.K_ESCAPE: 'escape',
	pygame.K_BACKSPACE: 'backspace', pygame.K_PERIOD: 'period',
	pygame.K_COMMA: 'comma', pygame.K_SLASH: 'slash', pygame.K_SEMICOLON: 'semicolon',
	pygame.K_KP3: 'kp_3', pygame.K_KP4: 'kp_4', pygame.K_KP5: 'kp_5',
	pygame.K_KP6: 'kp_6', pygame.K_KP7: 'kp_7', pygame.K_KP8: 'kp_8',
	pygame.K_KP9: 'kp_9', pygame.K_KP_PERIOD: 'kp_decimal',
}


class FlightSimApp:
	def __init__(self):
		pygame.init()
		self.fullscreen = False if IS_WEB else cfg.START_FULLSCREEN
		self.screen = pygame.display.set_mode((cfg.SCREEN_WIDTH, cfg.SCREEN_HEIGHT), 0 if IS_WEB else (pygame.FULLSCREEN if self.fullscreen else pygame.RESIZABLE))
		pygame.display.set_caption("Sky Fury: Interceptor")
		if IS_WEB:
			try:
				import platform
				doc = platform.window.document
				doc.body.style.background = "#0b1320"
				doc.body.style.margin = "0"
				doc.body.style.overflow = "hidden"
				canvas = doc.getElementById("canvas")
				if canvas:
					canvas.style.position = "fixed"
					canvas.style.inset = "0"
					canvas.style.margin = "auto"
					canvas.style.width = "100vw"
					canvas.style.height = "56.25vw"
					canvas.style.maxHeight = "100vh"
					canvas.style.maxWidth = "177.78vh"
					canvas.style.zIndex = "9999"
			except Exception:
				pass

		self.mission = MissionManager()
		self.plane = Aircraft()
		self.weapons = WeaponSystem()
		self.enemies = EnemySystem()
		self.world = WorldEnvironment()
		self.renderer = GameRenderer(self.screen, self.world)
		self.gamepad = GamepadController()
		self.touch = TouchController()
		if not IS_WEB:
			w, h = self.screen.get_size()
			self.on_resize(w, h)
		self.sfx = SoundFX()
		self.keys = set()
		self.running = True

		self.carrier = {"x": 5200.0, "half_w": 360.0, "water_half_w": 950.0, "deck_alt": 24.0, "serviced": False}
		self.tanker = {"x": 3600.0, "alt": 950.0, "speed": 165.0, "serviced": False}

		self.in_menu = True
		self.menu_nav_cooldown = 0.0
		self.warning_beep_timer = 0.0
		self.last_time = time.perf_counter()

	def on_resize(self, width, height):
		if width > 100 and height > 100:
			self.world.resize(width, height)
			self.renderer.resize(width, height)
			self.touch.resize(width, height)
			self.plane.set_screen_width(width)
			self.weapons.screen_width = width
			self.enemies.screen_width = width

	def toggle_fullscreen(self, force_state=None):
		if IS_WEB:
			return
		self.fullscreen = not self.fullscreen if force_state is None else force_state
		flags = pygame.FULLSCREEN if self.fullscreen else pygame.RESIZABLE
		self.screen = pygame.display.set_mode((cfg.SCREEN_WIDTH, cfg.SCREEN_HEIGHT), flags)
		self.renderer.surface = self.screen
		w, h = self.screen.get_size()
		self.on_resize(w, h)

	def launch_mission(self):
		self.plane.apply_preset(self.mission.aircraft_name)
		self.plane.reset()
		self.weapons.apply_loadout(self.mission.equipped_weapons)
		self.weapons.reset()
		self.enemies.reset()
		self.mission.reset()
		self.world.reset()
		self.carrier = {"x": 5200.0, "half_w": 360.0, "water_half_w": 950.0, "deck_alt": 24.0, "serviced": False}
		self.tanker = {"x": 3600.0, "alt": 950.0, "speed": 165.0, "serviced": False}
		self.in_menu = False
		self.last_time = time.perf_counter()

	def try_launch_or_unlock(self):
		if self.mission.in_armory:
			status = self.mission.try_buy_or_equip_weapon()
			self.sfx.play("wave_clear" if status in ("unlocked", "equipped") else "damage")
			return
		status = self.mission.try_unlock_selected()
		if status == "unlocked":
			self.sfx.play("wave_clear")
			return
		elif status == "insufficient":
			self.sfx.play("damage")
			return
		self.launch_mission()

	def handle_key_down(self, key):
		self.keys.add(key)

		if key == 'f11':
			self.toggle_fullscreen()
			return
		elif key == 'f1':
			self.mission.add_cheat_coins(10000)
			if not self.in_menu and not self.plane.crashed:
				self.plane.hp = self.plane.max_hp
			self.sfx.play("wave_clear")
			return
		elif key == 'f2':
			touch_on = self.touch.toggle_dev_mode()
			self.mission.menu_notice = f"TOUCH CONTROLS: {'ON' if touch_on else 'OFF'}"
			self.mission.menu_notice_timer = 2.5
			self.sfx.play("wave_clear")
			return
		elif key == 'f3':
			if self.mission.tutorial_active:
				self.mission.tutorial_active = False
				self.mission.tutorial_done = True
				self.mission.save_progress()
				self.sfx.play("wave_clear")
			return
		elif key == 'escape':
			if self.fullscreen:
				self.toggle_fullscreen(False)
				return
			elif not self.in_menu:
				self.in_menu = True
				return
		elif key == 'f10':
			self.sfx.toggle_mute()
			return

		if self.in_menu:
			if key == 'tab':
				self.mission.in_armory = not self.mission.in_armory
				self.sfx.play("wave_clear")
				return
			if self.mission.in_armory:
				if key in NAV_LEFT_KEYS:
					self.mission.cycle_weapon_cat(-1)
				elif key in NAV_RIGHT_KEYS:
					self.mission.cycle_weapon_cat(1)
				elif key in NAV_UP_KEYS:
					self.mission.cycle_weapon_item(-1)
				elif key in NAV_DOWN_KEYS:
					self.mission.cycle_weapon_item(1)
				elif key in CONFIRM_KEYS:
					self.try_launch_or_unlock()
			else:
				if key in NAV_UP_KEYS:
					self.mission.cycle_aircraft(-1)
				elif key in NAV_DOWN_KEYS:
					self.mission.cycle_aircraft(1)
				elif key in NAV_LEFT_KEYS:
					self.mission.cycle_difficulty(-1)
				elif key in NAV_RIGHT_KEYS:
					self.mission.cycle_difficulty(1)
				elif key in CONFIRM_KEYS:
					self.try_launch_or_unlock()
			return
		if self.plane.crashed:
			if key in ('r', 'kp_enter', 'return'):
				self.launch_mission()
			elif key in ('h', 'escape', 'backspace'):
				self.in_menu = True
			return

		if key in GEAR_KEYS:
			self.plane.toggle_gear()
		elif key in FLARE_KEYS:
			if self.plane.flare_cooldown <= 0 and self.plane.altitude > 5:
				self.plane.deploy_flares()
				self.sfx.play("flare")
		elif key in MISSILE_KEYS:
			if self.weapons.missile_cooldown <= 0:
				self.weapons.fire_missile(self.plane, self.enemies)
				self.sfx.play("missile")
		elif key in SPECIAL_KEYS:
			sfx_name = self.weapons.fire_special(self.plane, self.enemies)
			if sfx_name:
				self.sfx.play(sfx_name)

	def process_events(self):
		for event in pygame.event.get():
			if event.type == pygame.QUIT:
				self.running = False
			elif event.type == pygame.VIDEORESIZE and not self.fullscreen:
				self.screen = pygame.display.set_mode((event.w, event.h), pygame.RESIZABLE)
				self.renderer.surface = self.screen
				self.on_resize(event.w, event.h)
			elif event.type == pygame.KEYDOWN:
				mapped = PYGAME_KEY_MAP.get(event.key)
				if mapped:
					self.handle_key_down(mapped)
			elif event.type == pygame.KEYUP:
				mapped = PYGAME_KEY_MAP.get(event.key)
				if mapped:
					self.keys.discard(mapped)
			else:
				self.touch.handle_event(
					event,
					self.in_menu,
					self.mission,
					self.try_launch_or_unlock,
					self.plane.crashed,
					self.launch_mission,
					lambda: setattr(self, "in_menu", True)
				)

	def step_frame(self):
		frame_start = time.perf_counter()
		dt = min(0.033, max(0.001, frame_start - self.last_time))
		self.last_time = frame_start

		self.process_events()
		pad = self.touch.merge_into_pad(self.gamepad.poll())

		if self.in_menu:
			if self.mission.menu_notice_timer > 0:
				self.mission.menu_notice_timer = max(0.0, self.mission.menu_notice_timer - dt)
			if self.menu_nav_cooldown > 0:
				self.menu_nav_cooldown = max(0.0, self.menu_nav_cooldown - dt)
			else:
				if pad["toggle_gear"]:
					self.mission.in_armory = not self.mission.in_armory
					self.menu_nav_cooldown = 0.25
				elif self.mission.in_armory:
					if pad["pitch_axis"] > 0.5:
						self.mission.cycle_weapon_item(-1)
						self.menu_nav_cooldown = 0.22
					elif pad["pitch_axis"] < -0.5:
						self.mission.cycle_weapon_item(1)
						self.menu_nav_cooldown = 0.22
					elif pad["throttle_axis"] < -0.5 or pad["throttle_down"]:
						self.mission.cycle_weapon_cat(-1)
						self.menu_nav_cooldown = 0.22
					elif pad["throttle_axis"] > 0.5 or pad["throttle_up"]:
						self.mission.cycle_weapon_cat(1)
						self.menu_nav_cooldown = 0.22
				else:
					if pad["pitch_axis"] > 0.5:
						self.mission.cycle_aircraft(-1)
						self.menu_nav_cooldown = 0.22
					elif pad["pitch_axis"] < -0.5:
						self.mission.cycle_aircraft(1)
						self.menu_nav_cooldown = 0.22
					elif pad["throttle_axis"] < -0.5 or pad["throttle_down"]:
						self.mission.cycle_difficulty(-1)
						self.menu_nav_cooldown = 0.22
					elif pad["throttle_axis"] > 0.5 or pad["throttle_up"]:
						self.mission.cycle_difficulty(1)
						self.menu_nav_cooldown = 0.22

			if (pad["fire_gun"] or pad["restart"]) and self.menu_nav_cooldown <= 0:
				self.try_launch_or_unlock()
				self.menu_nav_cooldown = 0.25

			self.renderer.render_menu(self.mission, pad["connected"], self.touch)
			pygame.display.flip()
			return

		if self.plane.crashed:
			if pad["restart"]:
				self.launch_mission()
			elif pad["toggle_gear"]:
				self.in_menu = True
		else:
			if pad["toggle_gear"]:
				self.plane.toggle_gear()
			if pad["deploy_flares"] and self.plane.flare_cooldown <= 0 and self.plane.altitude > 5:
				self.plane.deploy_flares()
				self.sfx.play("flare")
			if pad["fire_missile"] and self.weapons.missile_cooldown <= 0:
				self.weapons.fire_missile(self.plane, self.enemies)
				self.sfx.play("missile")
			if (any(k in self.keys for k in BOMB_KEYS) or pad["drop_bomb"]) and self.weapons.bomb_cooldown <= 0 and self.plane.altitude > 10:
				self.weapons.drop_bomb(self.plane)
				self.sfx.play("bomb")
			if pad.get("fire_special"):
				sfx_name = self.weapons.fire_special(self.plane, self.enemies)
				if sfx_name:
					self.sfx.play(sfx_name)
			if (any(k in self.keys for k in GUN_KEYS) or pad["fire_gun"]) and self.weapons.gun_cooldown <= 0:
				self.weapons.fire_vulcan(self.plane)
				self.sfx.play("vulcan")

		prev_boss_alive = (self.enemies.boss is not None)
		prev_hp = int(self.plane.hp)
		prev_explosions = len(self.weapons.explosions)

		dx = self.plane.update(self.keys, pad, dt, self.mission.weather, self.carrier, self.tanker)
		self.carrier["x"] -= dx
		if self.carrier["x"] < -950:
			self.carrier["x"] = self.renderer.width + 5200.0
			self.carrier["serviced"] = False

		self.tanker["x"] += (self.tanker["speed"] * cfg.HORIZ_SPEED_SCALE * dt) - dx
		if self.tanker["x"] < -600 or self.tanker["x"] > self.renderer.width + 6500.0:
			self.tanker["x"] = self.renderer.width + 4200.0
			self.tanker["alt"] = 850.0 + (self.mission.wave % 3) * 150.0
			self.tanker["serviced"] = False

		if self.plane.carrier_event:
			self.weapons.score += 500
			self.weapons.special_cooldown = 0.0
			self.mission.banner_title = "⚓ CARRIER ARRESTED LANDING! ⚓"
			self.mission.banner_subtitle = "+60 HP REPAIRED | SPECIAL REARMED | +500 COINS!"
			self.mission.wave_banner_timer = 3.2
			self.sfx.play("wave_clear")

		if self.plane.tanker_event:
			self.weapons.score += 400
			self.weapons.special_cooldown = 0.0
			self.mission.banner_title = "⛽ AERIAL REFUELING COMPLETE! ⛽"
			self.mission.banner_subtitle = "+50 HP REPAIRED | SPECIAL REARMED | +400 COINS!"
			self.mission.wave_banner_timer = 3.2
			self.sfx.play("wave_clear")

		self.world.update(dx, self.mission.weather, dt)
		self.enemies.update(self.plane, self.weapons, self.mission, dx, dt)
		self.weapons.update(self.plane, dx, self.enemies, self.mission, dt)

		if int(self.plane.hp) < prev_hp:
			self.sfx.play("damage")
			if self.plane.crash_reason != "CAUGHT IN OWN NUCLEAR BLAST!":
				self.world.trigger_shake(12.0, 0.30)
		elif len(self.weapons.explosions) > prev_explosions:
			self.sfx.play("explosion")

		if any(e.is_nuke and e.age == 0.0 for e in self.weapons.explosions[prev_explosions:]):
			self.world.trigger_shake(22.0, 0.65)
		elif prev_boss_alive and self.enemies.boss is None:
			self.world.trigger_shake(18.0, 0.55)

		if self.enemies.aa_missiles and not self.plane.crashed:
			self.warning_beep_timer -= dt
			if self.warning_beep_timer <= 0:
				self.sfx.play("warning")
				self.warning_beep_timer = 0.55
		else:
			self.warning_beep_timer = 0.0

		if self.mission.update(self.plane, self.weapons.score, dt, self.weapons) is True:
			self.sfx.play("wave_clear")
			if self.mission.is_boss_wave:
				self.enemies.spawn_boss(self.mission.wave)

		self.renderer.render(self.plane, self.weapons, self.enemies, self.mission, self.carrier, self.tanker, self.touch)
		pygame.display.flip()


async def main():
	app = FlightSimApp()
	clock = pygame.time.Clock()
	while app.running:
		app.step_frame()
		if not IS_WEB:
			clock.tick(60)
		await asyncio.sleep(0)
	app.sfx.close()
	pygame.quit()


if __name__ == "__main__":
	asyncio.run(main())
