"""Find and run Jena's command-line tools and Fuseki.

Jena comes as two downloads: ``apache-jena-X`` holds the TDB2 tools in
``bin/`` (``bat/`` on Windows), and ``apache-jena-fuseki-X`` holds
``fuseki-server`` at its top level. Each tool is looked up in its
folder when one is given, and on PATH otherwise. ``shutil.which``
finds ``tdb2.tdbloader.bat`` and ``fuseki-server.bat`` on Windows, and
the tools are run without a shell.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path


# Folders of each download that hold the tools, by platform.
_JENA_DIRS = ("bat", "bin") if sys.platform == "win32" else ("bin",)
_FUSEKI_DIRS = (".",)

FUSEKI_SERVER = "fuseki-server"


class ToolNotFoundError(FileNotFoundError):
	"""Raised when a Jena or Fuseki tool cannot be found."""


class JenaError(RuntimeError):
	"""Raised when a Jena tool exits with an error."""


class Jena:
	"""Runs Jena's TDB2 tools and Fuseki.

	Args:
		home: Folder of the Jena download (``apache-jena-X``), or ``None``
			to find the TDB2 tools on PATH.
		fuseki_home: Folder of the Fuseki download
			(``apache-jena-fuseki-X``), or ``None`` to find
			``fuseki-server`` on PATH.
		runner: Function with ``subprocess.run``'s signature; tests
			replace it.
	"""

	def __init__(self, home=None, fuseki_home=None, runner=subprocess.run):
		self.home = Path(home) if home is not None else None
		self.fuseki_home = Path(fuseki_home) if fuseki_home is not None else None
		self.runner = runner

	def tool(self, name):
		"""Return the path of a tool, such as ``"tdb2.tdbloader"`` or ``"fuseki-server"``.

		Raises:
			ToolNotFoundError: If it is not in its folder (when one is set) or on PATH.
		"""
		if name == FUSEKI_SERVER:
			home, dirs, setting = self.fuseki_home, _FUSEKI_DIRS, "fuseki_home"
		else:
			home, dirs, setting = self.home, _JENA_DIRS, "home"

		if home is not None:
			search = [home / folder for folder in dirs]
			found = shutil.which(name, path=_join(search))

			if found is None:
				raise ToolNotFoundError(
					f"{name} not found in {', '.join(str(folder) for folder in search)}; "
					f"check [jena] {setting} in the config"
				)
		else:
			found = shutil.which(name)

			if found is None:
				raise ToolNotFoundError(
					f"{name} not found on PATH; add the Jena folders to PATH or set [jena] {setting} in the config"
				)

		return Path(found)

	def command(self, name, *args):
		"""Return the argument list that runs ``name`` with ``args``."""
		return [str(self.tool(name)), *(str(arg) for arg in args)]

	def run(self, name, *args, capture=False):
		"""Run a tool and wait for it.

		With ``capture``, return its standard output as text; otherwise
		its output goes to the terminal.

		Raises:
			ToolNotFoundError: If the tool cannot be found.
			JenaError: If it exits with an error.
		"""
		command = self.command(name, *args)
		result = self.runner(command, capture_output=capture, text=capture, check=False)

		if result.returncode != 0:
			detail = f": {_last_lines(result.stderr)}" if capture and result.stderr else ""
			raise JenaError(f"{name} failed with exit code {result.returncode}{detail}")

		return result.stdout if capture else None


def _join(folders):
	return os.pathsep.join(str(folder) for folder in folders)


def _last_lines(text, count=3):
	"""The last few lines of a tool's error output, without Java stack frames."""
	lines = [
		line.strip()
		for line in text.splitlines()
		if line.strip() and not line[0].isspace() and not line.startswith("Picked up ")
	]

	return " | ".join(lines[-count:])
