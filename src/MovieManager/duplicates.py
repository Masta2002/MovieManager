#
#  MovieManager
#
#
#  Coded by ims (c) 2018-2025
#  Support: openpli.org
#
#  This program is free software; you can redistribute it and/or
#  modify it under the terms of the GNU General Public License
#  as published by the Free Software Foundation; either version 2
#  of the License, or (at your option) any later version.
#
#  This program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#

from Components.ActionMap import HelpableActionMap
from Components.MenuList import MenuList
from Screens.MessageBox import MessageBox

from . import _, ngettext
from .listscreen import ListScreen
from .myselectionlist import duplicateKey
from .ui import cfg


class duplicatesList(ListScreen):
	def __init__(self, session, filename):
		ListScreen.__init__(self, session, "")
		self.text = _(
				"Duplicates are detected based on the part of the title up to the selected comma ',' "
				"(because some programs are re-broadcast with an additional phrase in the title), "
				"or on the whole title. Therefore, some duplicates may not be actual duplicates."
		)
		self.comma = cfg.comma.value
		self.filename = filename
		self["key_red"].setText(_("Cancel"))
		self["config"] = MenuList([])
		self.reloadList()

		self["actions"] = HelpableActionMap(self, ["OkCancelActions", "ColorActions"],
			{
				"cancel": (self.exit, _("Close the window with duplicates")),
				"red": (self.exit, _("Close the window with duplicates")),
				"yellow": (self.prevCommaPosition, _("Shorter part of title (earlier comma) for comparison")),
				"blue": (self.nextCommaPosition, _("Longer part of title (later comma or full) for comparison")),
				"ok": (self.info, _("Shows and hides info for the selected item")),
			})

	def commaTxt(self):
		if self.comma == 3:
			return _("as whole titles")
		return _("up to %s") % "".join("...[,]" if x == self.comma else "...," for x in range(3))

	def reloadList(self):
		lines = self.checkDuplicates()
		self["config"].setList(lines)
		self.setTitle(_("Duplicates (titles compared %s)") % self.commaTxt())
		self["description"].setText(self.text + ngettext("\nFound %d possible duplicate.", "\nFound %d possible duplicates.", len(lines)) % len(lines))
		self["key_yellow"].setText(_("Less of title") if self.comma != 0 else "")
		self["key_blue"].setText(_("More of title") if self.comma != 3 else "")

	def prevCommaPosition(self):
		self.comma = max(self.comma - 1, 0)
		self.reloadList()

	def nextCommaPosition(self):
		self.comma = min(self.comma + 1, 3)
		self.reloadList()

	def checkDuplicates(self):
		groups = {}  # The csv file has the order of the list, the same titles need not be one below the other.
		self.header = []
		try:
			with open(self.filename, encoding="utf-8-sig", errors="replace") as f:
				self.header = f.readline().strip().split(";")
				for line in map(str.strip, f):
					if line:
						groups.setdefault(duplicateKey(line.split(";", 1)[0], self.comma), []).append(line)
		except OSError as err:
			print(f"[MovieManager] cannot read '{self.filename}': {err}")
		return [line for group in groups.values() if len(group) > 1 for line in group]

	def info(self):
		item = self["config"].getCurrent()
		if item:
			par = item.split(";")
			if len(par) == 7 and len(self.header) == 7:
				unit = self.header[1].partition("[")[2].partition("]")[0]  # Empty when the unit is behind the values.
				text = "\n".join((
					f"\n{par[0]}\n",
					f"{_('Size:')}\t{par[1]} {unit}",
					f"{_('Duration:')}\t{par[2]}",
					f"{_('Location:')}\t{par[3]}",
					f"{_('Service:')}\t{par[4]}",
					f"{_('Recorded:')}\t{'.'.join(par[5].split('.')[::-1])}, {par[6]}"
				))
			else:
				text = item
			self.session.open(MessageBox, text, type=MessageBox.TYPE_INFO, skin_name="MessageBoxSimple")

	def exit(self):
		cfg.comma.value = self.comma
		cfg.comma.save()
		self.close()
