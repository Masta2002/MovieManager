from Components.Label import Label
from Components.Pixmap import Pixmap
from Components.Sources.StaticText import StaticText
from Screens.HelpMenu import HelpableScreen
from Screens.Screen import Screen
from Screens.Setup import Setup


class ListScreen(Screen, HelpableScreen):
	"""A list that looks like the setup screens, so it fits every skin and every resolution."""

	skin = getattr(Setup, "skin", None)  # Not every image has it in the class.

	def __init__(self, session, title):
		Screen.__init__(self, session)
		HelpableScreen.__init__(self)
		self.skinName = [self.__class__.__name__, "Setup"]
		self.setTitle(title)
		self["HelpWindow"] = Pixmap()  # This and the image are parts of the setup screen of many skins.
		if hasattr(self, "setImage"):  # not in openHDF
			self.setImage("MovieManager", "setup")
		for key in ("key_red", "key_green", "key_yellow", "key_blue"):
			self[key] = StaticText()
		self["description"] = Label()
		self["footnote"] = Label()
