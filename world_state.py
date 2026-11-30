import math
import random
from dataclasses import dataclass
import config as cfg

@dataclass
class Cloud:
	x: float
	y: float
	size: float
	layer: float

@dataclass
class Star:
	x: float
	y: float
	size: int
	phase: float

@dataclass
class WindStreak:
	x: float
	y: float
	length: float

class WorldEnvironment:
	def __init__(self, width=cfg.SCREEN_WIDTH, height=cfg.SCREEN_HEIGHT):
		self.width = width
		self.height = height
		self.scroll_x = 0.0
		self.time = 0.0
		self.radar_angle = 0.0
		self.lightning_timer = 0.0
		self.shake_timer = 0.0
		self.shake_intensity = 0.0
		self.shake_x = 0.0
		self.shake_y = 0.0
		self.clouds = [
			Cloud(random.randint(0, width), random.randint(50, 410), random.randint(60, 130), random.uniform(0.22, 0.48))
			for _ in range(12)
		]
		self.stars = [
			Star(random.randint(0, width), random.randint(0, height), random.choice((1, 2, 2, 3)), random.uniform(0, 6.28))
			for _ in range(150)
		]
		self.wind_streaks = [
			WindStreak(random.randint(0, width), random.randint(40, height - 100), random.randint(22, 55))
			for _ in range(24)
		]
		self.raindrops = [(random.randint(0, width), random.randint(0, height)) for _ in range(95)]
		self.far_mountains = [(i * 260, random.randint(120, 225)) for i in range(12)]
		self.mid_mountains = [(i * 190, random.randint(65, 135)) for i in range(15)]
		self.trees = [(i * 95 + random.randint(-20, 20), random.randint(12, 24)) for i in range(28)]

	def reset(self):
		self.scroll_x = 0.0
		self.time = 0.0
		self.radar_angle = 0.0
		self.lightning_timer = 0.0
		self.shake_timer = 0.0
		self.shake_intensity = 0.0
		self.shake_x = 0.0
		self.shake_y = 0.0

	def trigger_shake(self, intensity=8.0, duration=0.25):
		if intensity >= self.shake_intensity or self.shake_timer <= 0:
			self.shake_intensity = intensity
			self.shake_timer = duration

	def resize(self, width, height):
		if width > 100 and height > 100 and (width != self.width or height != self.height):
			self.width = width
			self.height = height
			self.stars = [
				Star(random.randint(0, width), random.randint(0, height), random.choice((1, 2, 2, 3)), random.uniform(0, 6.28))
				for _ in range(150)
			]
			self.wind_streaks = [
				WindStreak(random.randint(0, width), random.randint(40, height - 100), random.randint(22, 55))
				for _ in range(24)
			]
			self.raindrops = [(random.randint(0, width), random.randint(0, height)) for _ in range(95)]

	def update(self, dx, weather="CLEAR DAY", dt=0.016):
		self.scroll_x += dx
		self.time += dt
		self.radar_angle = (self.radar_angle + 210.0 * dt) % 360.0

		if self.shake_timer > 0:
			self.shake_timer = max(0.0, self.shake_timer - dt)
			mag = self.shake_intensity * (self.shake_timer / 0.30)
			self.shake_x = random.uniform(-mag, mag)
			self.shake_y = random.uniform(-mag, mag)
		else:
			self.shake_intensity = 0.0
			self.shake_x = 0.0
			self.shake_y = 0.0

		if self.lightning_timer > 0:
			self.lightning_timer = max(0.0, self.lightning_timer - dt)
		elif weather == "THUNDERSTORM" and random.random() < 0.006:
			self.lightning_timer = 0.14

		for cloud in self.clouds:
			cloud.x -= (dx * cloud.layer * 0.55) + (4.0 * dt)
			if cloud.x < -180:
				cloud.x = self.width + 90
				cloud.y = random.randint(50, 410)

		for ws in self.wind_streaks:
			ws.x -= max(3.5, dx * 0.95)
			if ws.x < -70:
				ws.x = self.width + random.randint(20, 120)
				ws.y = random.randint(30, max(120, self.height - 90))

		if weather == "THUNDERSTORM":
			for i, (rx, ry) in enumerate(self.raindrops):
				rx = (rx - max(7.0, dx * 0.65 + 5.0)) % self.width
				ry = (ry + 16.0) % self.height
				self.raindrops[i] = (rx, ry)
