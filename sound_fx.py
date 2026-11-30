import math
import os
import random
import struct
import tempfile
import time
import pygame


class SoundFX:
	def __init__(self):
		self.muted = False
		self.closed = False
		self.sounds = {}
		self.last_played = {}
		self.sample_rate = 16000
		self.enabled = False
		try:
			if not pygame.mixer.get_init():
				pygame.mixer.init(frequency=self.sample_rate, size=-16, channels=1, buffer=512)
			pygame.mixer.set_num_channels(16)
			self.enabled = True
		except pygame.error:
			self.enabled = False

	def toggle_mute(self):
		self.muted = not self.muted

	def close(self):
		self.closed = True
		if self.enabled:
			try:
				pygame.mixer.stop()
			except pygame.error:
				pass

	def _build_one(self, name):
		specs = {
			"vulcan": (0.05, lambda t, d: (0.45 * math.sin(2 * math.pi * (160 - 90 * (t / d)) * t) + 0.25 * random.uniform(-1, 1)) * (1.0 - t / d)),
			"missile": (0.22, lambda t, d: (0.30 * math.sin(2 * math.pi * (320 + 680 * (t / d)) * t) + 0.35 * random.uniform(-1, 1) * (0.4 + 0.6 * (t / d))) * (1.0 - 0.5 * (t / d))),
			"bomb": (0.20, lambda t, d: 0.35 * math.sin(2 * math.pi * (620 - 380 * (t / d)) * t) * (1.0 - 0.4 * (t / d))),
			"flare": (0.12, lambda t, d: (0.35 * math.sin(2 * math.pi * (1150 + 450 * math.sin(40 * t)) * t) + 0.20 * random.uniform(-1, 1)) * (1.0 - t / d)),
			"warning": (0.11, lambda t, d: 0.32 * math.sin(2 * math.pi * (1050 if t < 0.055 else 1320) * t)),
			"wave_clear": (0.26, lambda t, d: 0.35 * math.sin(2 * math.pi * (523.25 if t < 0.08 else (659.25 if t < 0.16 else 783.99)) * t) * (1.0 - 0.4 * (t / d))),
			"damage": (0.16, lambda t, d: (0.50 * math.sin(2 * math.pi * 110 * t) + 0.40 * random.uniform(-1, 1)) * (1.0 - t / d)),
		}
		if name == "explosion":
			low_state = 0.0
			def exp_fn(t, d):
				nonlocal low_state
				low_state = 0.88 * low_state + 0.12 * random.uniform(-1, 1)
				return (0.65 * math.sin(2 * math.pi * (95 - 55 * (t / d)) * t) + 1.4 * low_state) * ((1.0 - t / d) ** 1.4)
			duration, sample_fn = 0.32, exp_fn
		elif name in specs:
			duration, sample_fn = specs[name]
		else:
			return None

		num_samples = int(self.sample_rate * duration)
		pcm = bytearray(num_samples * 2)
		for i in range(num_samples):
			t = i / self.sample_rate
			env = (i / 120.0) if i < 120 else (((num_samples - i) / 160.0) if num_samples - i < 160 else 1.0)
			val = max(-1.0, min(1.0, sample_fn(t, duration) * env))
			struct.pack_into("<h", pcm, i * 2, int(val * 24000))

		data_size = len(pcm)
		header = struct.pack(
			"<4sI4s4sIHHIIHH4sI",
			b"RIFF", 36 + data_size, b"WAVE",
			b"fmt ", 16, 1, 1, self.sample_rate, self.sample_rate * 2, 2, 16,
			b"data", data_size
		)
		filepath = os.path.join(tempfile.gettempdir(), f"sf_{name}.wav")
		with open(filepath, "wb") as f:
			f.write(header)
			f.write(pcm)
		try:
			snd = pygame.mixer.Sound(filepath)
			self.sounds[name] = snd
			return snd
		except pygame.error:
			self.sounds[name] = None
			return None

	def play(self, effect):
		if self.muted or self.closed or not self.enabled:
			return
		now = time.perf_counter()
		if now - self.last_played.get(effect, 0.0) < (0.07 if effect == "vulcan" else 0.04):
			return
		self.last_played[effect] = now
		snd = self.sounds.get(effect) if effect in self.sounds else self._build_one(effect)
		if snd is not None:
			try:
				snd.play()
			except pygame.error:
				pass
