# Files that belong to a movie, running recordings and free space. No screens in here.
import os
import re
from itertools import takewhile

import NavigationInstance

from Components.MovieList import AUDIO_EXTENSIONS, DVD_EXTENSIONS, MOVIE_EXTENSIONS

try:
	from Tools.MovieMaintenance import movieMaintenanceState
except ImportError:  # Only openATV 8.1 has a cache of the directories.
	movieMaintenanceState = None

MEDIA_EXTENSIONS = MOVIE_EXTENSIONS | AUDIO_EXTENSIONS | DVD_EXTENSIONS
# "movie.srt", "movie.de.srt", "movie.poster.jpg", "movie.ts.jpg"
SIDECAR = re.compile(r"\.(?:[\w-]{2,12}\.){0,2}(?:srt|sub|idx|ssa|ass|vtt|smi|txt|nfo|jpg|jpeg|png|webp)", re.IGNORECASE)


def isRecording(path):
	"""True if enigma2 is writing this file just now."""
	timers = getattr(NavigationInstance.instance, "RecordTimer", None)
	name = os.path.splitext(os.path.realpath(path))[0]
	for timer in getattr(timers, "timer_list", []):
		filename = getattr(timer, "Filename", None)
		if filename and timer.isRunning() and not timer.justplay and os.path.realpath(filename) == name:
			return True
	return False


def filesChanged(paths):
	"""The movie list of enigma2 can keep the content of directories."""
	if movieMaintenanceState:
		movieMaintenanceState.invalidate(tuple(paths))


def sidecarFiles(path, listings=None):
	"""Subtitles, pictures and texts with the name of the movie. Never those of another movie.

	listings: dict that keeps the content of the directories while several files are processed
	"""
	directory, filename = os.path.split(path)
	base, extension = os.path.splitext(filename)
	if not base or extension.lower() not in MEDIA_EXTENSIONS or not os.path.isfile(path):
		return []
	listings = {} if listings is None else listings
	if directory not in listings:
		try:
			listings[directory] = os.listdir(directory)
		except OSError as err:
			print(f"[MovieManager] cannot read '{directory}': {err}")
			return []
	names = [x for x in listings[directory] if x.startswith(base) and x != filename]
	others = [os.path.splitext(x)[0] for x in names if os.path.splitext(x)[1].lower() in MEDIA_EXTENSIONS]
	if base in others:
		return []  # "movie.ts" and "movie.mkv" share the files.
	others = tuple(f"{x}." for x in others)  # "movie.part2.srt" belongs to "movie.part2.mkv"
	files = [os.path.join(directory, x) for x in sorted(names) if SIDECAR.fullmatch(x[len(base):]) and not x.startswith(others)]
	return [x for x in files if os.path.isfile(x)]


def systemFiles(path):
	"""The files enigma2 itself makes for a recording: parts, playback position, index, EPG."""
	files = [path + x for x in (".cuts", ".ap", ".sc")]
	files += takewhile(os.path.isfile, (f"{path}.{index:03d}" for index in range(1, 1000)))
	directory, filename = os.path.split(path)
	base, extension = os.path.splitext(filename)
	if os.path.isfile(path) and not any(os.path.exists(os.path.join(directory, base + x)) for x in MEDIA_EXTENSIONS if x != extension.lower()):
		files.append(os.path.join(directory, base + ".eit"))
	return [x for x in files if os.path.isfile(x)]


def renameTogether(path, newpath, sidecars):
	"""Rename a file and what belongs to it. FileExistsError before anything is changed."""
	base, newbase = os.path.splitext(path)[0], os.path.splitext(newpath)[0]
	pairs = [(path, newpath)]
	for name in systemFiles(path) + sidecars:
		pairs.append((name, newpath + name[len(path):] if name.startswith(path) else newbase + name[len(base):]))
	for old, new in pairs:
		if os.path.lexists(new) and not os.path.samefile(old, new):
			raise FileExistsError(new)  # os.rename would overwrite it.
	done = []
	try:
		for old, new in pairs:
			os.rename(old, new)
			done.append((old, new))
	except OSError:
		for old, new in reversed(done):
			os.rename(new, old)
		raise


def fileSize(path):
	try:
		return os.path.getsize(path)
	except OSError:
		return 0


def localFreeSpace(paths):
	"""Free bytes by path, only for local drives: a network drive that is switched off would block the GUI."""
	mounts = []
	try:
		with open("/proc/mounts", encoding="utf-8", errors="replace") as f:
			for line in f:
				device, mountpoint = line.split(" ", 2)[:2]
				mounts.append((mountpoint.replace("\\040", " "), device.startswith("/dev/")))
	except OSError:
		return {}
	result = {}
	for path in paths:
		found = max((x for x in mounts if path == x[0] or path.startswith(x[0].rstrip("/") + "/")), key=lambda x: len(x[0]), default=("/", False))
		if found[0] != "/" and found[1]:
			try:
				space = os.statvfs(path)
				result[path] = space.f_bavail * space.f_frsize
			except OSError:
				continue
	return result
