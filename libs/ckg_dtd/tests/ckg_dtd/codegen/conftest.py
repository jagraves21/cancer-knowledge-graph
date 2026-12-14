import importlib.util
import itertools
import sys

import pytest


_counter = itertools.count()


@pytest.fixture
def load_module(tmp_path):
	"""Import generated source as a real module and return it."""

	loaded = []

	def load(source):
		name = f"_generated_views_{next(_counter)}"
		path = tmp_path / f"{name}.py"
		path.write_text(source)

		spec = importlib.util.spec_from_file_location(name, path)
		module = importlib.util.module_from_spec(spec)
		sys.modules[name] = module
		spec.loader.exec_module(module)
		loaded.append(name)

		return module

	yield load

	for name in loaded:
		sys.modules.pop(name, None)
