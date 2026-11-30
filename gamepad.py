import pygame


class GamepadController:
	def __init__(self, joy_id=0):
		self.joy_id = joy_id
		self.joy = None
		self.connected = False
		self.prev_buttons = 0
		self.scan_timer = 0
		if not pygame.joystick.get_init():
			pygame.joystick.init()
		self._connect()

	def _connect(self):
		try:
			count = pygame.joystick.get_count()
			if count > 0:
				idx = self.joy_id if self.joy_id < count else 0
				self.joy = pygame.joystick.Joystick(idx)
				if not self.joy.get_init():
					self.joy.init()
				self.connected = True
				return True
		except pygame.error:
			pass
		self.joy = None
		self.connected = False
		return False

	def _deadzone(self, val, dz=0.22):
		if abs(val) < dz:
			return 0.0
		return max(-1.0, min(1.0, val))

	def poll(self):
		state = {
			"connected": False,
			"pitch_axis": 0.0,
			"throttle_axis": 0.0,
			"throttle_up": False,
			"throttle_down": False,
			"fire_gun": False,
			"fire_missile": False,
			"drop_bomb": False,
			"deploy_flares": False,
			"toggle_gear": False,
			"restart": False,
			"fire_special": False,
		}

		if self.joy is None or not self.joy.get_init():
			self.scan_timer = (self.scan_timer + 1) % 30
			if self.scan_timer != 0 or not self._connect():
				self.prev_buttons = 0
				return state

		try:
			if pygame.joystick.get_count() == 0:
				self.joy = None
				self.connected = False
				self.prev_buttons = 0
				return state

			state["connected"] = True
			num_axes = self.joy.get_numaxes()
			lx = self._deadzone(self.joy.get_axis(0)) if num_axes > 0 else 0.0
			ly = self._deadzone(self.joy.get_axis(1)) if num_axes > 1 else 0.0
			ry = self._deadzone(self.joy.get_axis(3)) if num_axes > 3 else 0.0

			state["pitch_axis"] = -ly
			state["throttle_axis"] = lx if abs(lx) >= abs(ry) else -ry

			if num_axes > 4:
				lt = self.joy.get_axis(4)
				if lt > 0.2:
					state["throttle_down"] = True
			if num_axes > 5:
				rt = self.joy.get_axis(5)
				if rt > 0.2:
					state["throttle_up"] = True

			if self.joy.get_numhats() > 0:
				hx, hy = self.joy.get_hat(0)
				if hy > 0:
					state["pitch_axis"] = 1.0
				elif hy < 0:
					state["pitch_axis"] = -1.0
				if hx > 0:
					state["throttle_up"] = True
				elif hx < 0:
					state["throttle_down"] = True

			btns = 0
			num_btns = min(16, self.joy.get_numbuttons())
			for i in range(num_btns):
				if self.joy.get_button(i):
					btns |= (1 << i)

			just_pressed = btns & ~self.prev_buttons
			self.prev_buttons = btns

			if btns & 32:
				state["throttle_up"] = True
			if btns & 1:
				state["fire_gun"] = True
			if just_pressed & 4:
				state["fire_missile"] = True
			if just_pressed & 2:
				state["drop_bomb"] = True
			if just_pressed & 8:
				state["deploy_flares"] = True
			if just_pressed & 16:
				state["toggle_gear"] = True
			if just_pressed & 64:
				state["fire_special"] = True
			if just_pressed & 128:
				state["restart"] = True
		except pygame.error:
			self.joy = None
			self.connected = False

		return state
