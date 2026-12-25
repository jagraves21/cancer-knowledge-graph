"""A ``Progress`` that records every call, for checking what a job reports."""

from ckg_utils.progress import Progress


class RecordingProgress(Progress):
	def __init__(self):
		self.total = None
		self.unit = None
		self.steps = 0
		self.bytes = 0
		self.items = {}
		self.ended = False
		self._current = None

	def begin(self, total, unit="item", name=None):
		self.total = total
		self.unit = unit

	def step(self, amount=1):
		self.steps += amount

	def received(self, amount):
		self.bytes += amount

	def start_item(self, name, total=None):
		self._current = name
		self.items[name] = 0

	def item_update(self, amount):
		self.items[self._current] += amount

	def end_item(self):
		self._current = None

	def end(self):
		self.ended = True
