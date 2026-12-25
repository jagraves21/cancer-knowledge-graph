import time


class Progress:
	"""Receives progress from a job; every method does nothing.

	A job has an outer count (files, records) and, for each item, an
	optional inner count (usually bytes):

	- ``begin(total, unit, name)`` before the first item; a job with
	  several phases calls it once per phase.
	- ``start_item(name, total)``, ``item_update(amount)`` as the item
	  moves, and ``end_item()`` when it is done.
	- ``step(amount)`` to advance the outer count.
	- ``received(amount)`` for bytes downloaded that belong to no item,
	  such as the replies of an API. Call it before the ``step`` they
	  complete.
	- ``end()`` at the end of each phase, also after an error.

	Subclass it and override what you need.
	"""

	def begin(self, total, unit="item", name=None):
		pass

	def step(self, amount=1):
		pass

	def received(self, amount):
		pass

	def start_item(self, name, total=None):
		pass

	def item_update(self, amount):
		pass

	def end_item(self):
		pass

	def end(self):
		pass


class TqdmProgress(Progress):
	"""Draw ``tqdm`` bars: one for the outer count and one for the current item.

	Bytes given to ``received`` are shown on the outer bar, with their
	average speed since ``begin``. That includes time spent waiting for
	replies and between requests.

	Args:
		file: Stream to draw on (default ``sys.stderr``).
		disable: Draw nothing, for example when not on a terminal.
	"""

	def __init__(self, *, file=None, disable=False):
		from tqdm import tqdm

		self._tqdm = tqdm
		self._options = {"file": file, "disable": disable, "dynamic_ncols": True}
		self._outer = None
		self._item = None
		self._received = 0
		self._started = None

	def begin(self, total, unit="item", name=None):
		self.end()
		self._received = 0
		self._started = time.monotonic()
		self._outer = self._tqdm(total=total, desc=name, unit=f" {unit}", position=0, **self._options)

	def step(self, amount=1):
		if self._outer is not None:
			self._outer.update(amount)

	def received(self, amount):
		if self._outer is None:
			return

		self._received += amount
		elapsed = time.monotonic() - self._started
		text = self._size(self._received)

		if elapsed > 0:
			text += f", {self._size(self._received / elapsed)}/s"

		# Drawn with the next step, or when the bar closes.
		self._outer.set_postfix_str(text, refresh=False)

	def _size(self, amount):
		return f"{self._tqdm.format_sizeof(amount, divisor=1024)}B"

	def start_item(self, name, total=None):
		self.end_item()
		self._item = self._tqdm(
			total=total,
			desc=name,
			unit="B",
			unit_scale=True,
			unit_divisor=1024,
			position=1,
			leave=False,
			**self._options,
		)

	def item_update(self, amount):
		if self._item is None:
			return

		self._item.update(amount)

		# Totals taken from a listing are rounded; never show over 100%.
		if self._item.total is not None and self._item.n > self._item.total:
			self._item.total = self._item.n

	def end_item(self):
		if self._item is not None:
			self._item.close()
			self._item = None

	def end(self):
		self.end_item()

		if self._outer is not None:
			self._outer.close()
			self._outer = None
