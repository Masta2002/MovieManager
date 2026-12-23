# The list of files as csv file.
import os
from time import localtime, strftime

from enigma import iServiceInformation

from ServiceReference import ServiceReference

from . import _

UNITS = {"GB": (1073741824, "%.2f"), "MB": (1048576, "%.0f"), "kB": (1024, "%.0f"), "B": (1, "%d")}


def boxName():
	try:
		with open("/etc/hostname", encoding="utf-8", errors="replace") as f:
			return f.readline().strip() or "e2"
	except OSError:
		return "e2"


def csvFilename(directory):
	return os.path.join(directory, f"movies-{boxName()}-{strftime('%Y%m%d-%H%M%S')}.csv")


def latestCsv(directory):
	try:
		files = [os.path.join(directory, x) for x in os.listdir(directory) if x.startswith("movies-") and x.endswith(".csv")]
		return max(files, key=os.path.getmtime, default=None)
	except OSError as err:
		print(f"[MovieManager] cannot read '{directory}': {err}")
		return None


def durationText(service, info, minutes=False):
	duration = info.getLength(service) if info else -1
	if duration <= 0:  # not known
		return ""
	if minutes:
		return f"{duration // 60}:{duration % 60:02d}"
	return f"{duration // 3600}:{duration // 60 % 60:02d}:{duration % 60:02d}"


def dateText(time, text):
	return strftime(text, localtime(time)) if time else ""


def serviceName(service, info):
	if not info:
		return ""
	name = ServiceReference(info.getInfoString(service, iServiceInformation.sServiceref)).getServiceName()
	if not name:
		path = service.getPath().split(" - ")
		if len(path) >= 3 and path[0][-13:].replace(" ", "").isdigit():
			return path[1]
	return name


def sizeText(size, unit):
	divisor, text = UNITS[unit]
	return text % (size / divisor) if size else ""


def columns(cfg, convertSize):
	"""The columns of the list: title and function(name, service, size, info, time) for the text."""
	def decimal(text):
		return text.replace(".", cfg.csv_ds.value)

	name = (_("name"), lambda name, *_args: name)
	path = (_("path"), lambda _name, service, *_args: os.path.dirname(service.getPath()))
	fullSize = (_("size"), lambda _name, _service, size, *_args: decimal(convertSize(size)))
	if not cfg.csv_extended.value:
		return [name, fullSize, path]
	result = [name]
	unit = cfg.units.value
	if unit == "behind":
		result.append(fullSize)
	elif unit != "no":
		result.append((_("size [%s]") % unit, lambda _name, _service, size, *_args: decimal(sizeText(size, unit))))
	duration = cfg.csv_duration.value
	if duration != "no":
		result.append((_("duration [%s]") % _("min") if duration == "min" else _("duration"), lambda _name, service, _size, info, _time: durationText(service, info, duration == "min")))
	result.append(path)
	if cfg.csv_servicename.value:
		result.append((_("service name"), lambda _name, service, _size, info, _time: serviceName(service, info)))
	if cfg.csv_date.value != "no":
		result.append((_("date"), lambda *args: dateText(args[-1], "%Y.%m.%d")))
	if cfg.csv_date.value == "date&time":
		result.append((_("time"), lambda *args: dateText(args[-1], "%H:%M")))
	return result


def writeCsv(filename, items, cfg, convertSize):
	"""items: (name, (service, size, info, time), index, selected)"""
	def line(values):
		return ";".join(str(x).replace(";", ",").replace("\n", " ") for x in values) + "\n"

	fields = columns(cfg, convertSize)
	with open(filename, "w", encoding="utf-8-sig", errors="replace") as f:
		f.write(line(title for title, text in fields))
		for item in items:
			f.write(line(text(item[0], *item[1]) for title, text in fields))
