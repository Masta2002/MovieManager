from os.path import join
from unicodedata import combining, normalize

from enigma import BT_KEEP_ASPECT_RATIO, BT_SCALE, RT_HALIGN_LEFT, RT_VALIGN_CENTER, eListboxPythonMultiContent, gFont, getDesktop

import skin
from Components.MenuList import MenuList
from Tools.Directories import SCOPE_GUISKIN, resolveFilename
from Tools.LoadPixmap import LoadPixmap

from . import PLUGINPATH


def alphabeticSortKey(text):
	# Letters with an accent are sorted next to the letter without it, independent of the language of the receiver.
	text = text or ""
	return "".join(x for x in normalize("NFKD", text) if not combining(x)).casefold(), text


def duplicateKey(title, commaIndex):
	# The title up to the selected comma (0 - 2) or the whole title (3), not case sensitive.
	title = title.strip()
	parts = title.split(",")
	if commaIndex != 3 and commaIndex < len(parts):
		title = ",".join(parts[:commaIndex + 1]).strip()
	return title.lower()


class MySelectionList(MenuList):
	"""List of the items (description, value, index, selected), the index of an item never changes."""

	def __init__(self):
		MenuList.__init__(self, [], content=eListboxPythonMultiContent)
		self.details = {}  # index: text in front of the description
		self.readSkinValues()

	def applySkin(self, desktop, screen):
		# Also called when the skin is changed without a restart: every row has positions and the icon of the skin.
		result = MenuList.applySkin(self, desktop, screen)
		self.readSkinValues()
		self.setList([self.entry(*x[0]) for x in self.list])
		return result

	def readSkinValues(self):
		desktop = getDesktop(0).size()
		factor = desktop.height() / 720
		font, size, height = (skin.fonts.get("ImsSelectionList") or skin.fonts.get("SelectionList") or ("Regular", int(20 * factor), int(30 * factor)))[:3]
		self.l.setFont(0, gFont(font, size))
		self.l.setItemHeight(height)
		self.textArea = skin.parameters.get("ImsSelectionListDescr", (height * 7 // 6, 0, desktop.width(), height))
		self.iconArea = skin.parameters.get("ImsSelectionListLock", (height // 8, height // 8, height * 3 // 4, height * 3 // 4))
		self.icon = LoadPixmap(join(PLUGINPATH, "images/select_on.svg"), width=self.iconArea[2], height=self.iconArea[3]) or LoadPixmap(resolveFilename(SCOPE_GUISKIN, "icons/lock_on.png"))

	def entry(self, description, value, index, selected):
		row = [
			(description, value, index, selected),
			(eListboxPythonMultiContent.TYPE_TEXT, *self.textArea, 0, RT_HALIGN_LEFT | RT_VALIGN_CENTER, self.details.get(index, "") + description)
		]
		if selected:
			row.append((eListboxPythonMultiContent.TYPE_PIXMAP_ALPHABLEND, *self.iconArea, self.icon, None, None, BT_SCALE | BT_KEEP_ASPECT_RATIO))
		return row

	def setItems(self, items):
		self.details = {}
		self.setList([self.entry(*x) for x in items])

	def len(self):
		return len(self.list)

	def getSelectionsList(self):
		return [x[0][:3] for x in self.list if x[0][3]]

	def toggleSelection(self):
		if self.list:
			position = self.getSelectedIndex()
			description, value, index, selected = self.list[position][0]
			self.list[position] = self.entry(description, value, index, not selected)
			self.setList(self.list)

	def toggleAllSelection(self):
		self.setList([self.entry(*x[0][:3], not x[0][3]) for x in self.list])

	def setSelected(self, indexes, selected):
		self.setList([self.entry(*x[0][:3], selected) if x[0][2] in indexes else x for x in self.list])

	def removeItems(self, indexes):
		self.setList([x for x in self.list if x[0][2] not in indexes])

	def changeItem(self, index, description, value):
		self.setList([self.entry(description, value, index, x[0][3]) if x[0][2] == index else x for x in self.list])

	def sortItems(self, key, reverse=False):
		self.setList(sorted(self.list, key=lambda x: key(x[0]), reverse=reverse))

	def duplicateKeys(self, comma_index):
		keys = [duplicateKey(x[0][0], comma_index) for x in self.list]
		seen = set()
		duplicates = set()
		for key in keys:
			(duplicates if key in seen else seen).add(key)
		return keys, duplicates

	def markDuplicates(self, comma_index):
		keys, duplicates = self.duplicateKeys(comma_index)
		self.setList([self.entry(*x[0][:3], key in duplicates) for key, x in zip(keys, self.list)])

	def keepOnlyDuplicates(self, comma_index, details):
		# The same titles are one below the other, the largest file first. details: function(value) for the text in front of the title
		keys, duplicates = self.duplicateKeys(comma_index)
		items = [(key, x[0]) for key, x in zip(keys, self.list) if key in duplicates]
		items.sort(key=lambda x: (alphabeticSortKey(x[0]), -x[1][1][1]))
		self.details = {x[2]: f"{details(x[1])}  " for key, x in items}
		self.setList([self.entry(*x[:3], False) for key, x in items])
