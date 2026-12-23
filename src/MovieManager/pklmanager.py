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

import os

from Components.ActionMap import HelpableActionMap
from Screens.MessageBox import MessageBox

from . import _, ngettext
from .listscreen import ListScreen
from .myselectionlist import MySelectionList
from .ui import PKLFILE


class pklMovieManager(ListScreen):
	def __init__(self, session, pkl_paths):
		ListScreen.__init__(self, session, _("Directories with local setting"))
		self.pklPaths = pkl_paths
		self.list = MySelectionList()
		self.list.setItems([(x, x, index, False) for index, x in enumerate(sorted(pkl_paths))])
		self["config"] = self.list
		self["key_red"].setText(_("Cancel"))
		self["key_yellow"].setText(_("Remove"))
		self["key_blue"].setText(_("Inversion"))
		self["description"].setText(_("Remove current item or select items with 'OK' or 'Inversion' and then use remove."))
		self["actions"] = HelpableActionMap(self, ["OkCancelActions", "ColorActions"],
			{
				"cancel": (self.close, _("Close")),
				"ok": (self.list.toggleSelection, _("Add or remove item of selection")),
				"red": (self.close, _("Close")),
				"blue": (self.list.toggleAllSelection, _("Invert selection")),
				"yellow": (self.remove, _("Remove")),
			})

	def selectedItems(self):
		current = self.list.getCurrent()
		return self.list.getSelectionsList() or ([current[0]] if current else [])

	def remove(self):
		selected = len(self.selectedItems())
		if selected:
			text = ngettext("Are you sure you want to delete %s setting?", "Are you sure you want to delete %s settings?", selected) % selected
			self.session.openWithCallback(self.deleteSelected, MessageBox, text, type=MessageBox.TYPE_YESNO, default=False)

	def deleteSelected(self, choice):
		if not choice:
			return
		errors = []
		for item in self.selectedItems():
			try:
				os.unlink(os.path.join(item[0], PKLFILE))
			except OSError as err:
				errors.append(str(err))
			else:
				self.list.removeItems({item[2]})
				self.pklPaths.remove(item[0])
		if errors:
			self.session.open(MessageBox, "\n".join([_("Delete failed!"), *errors[:5]]), type=MessageBox.TYPE_ERROR, timeout=5)
		elif not self.list.len():
			self.close()
