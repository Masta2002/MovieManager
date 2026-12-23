from Components.ActionMap import HelpableActionMap
from Components.ScrollLabel import ScrollLabel
from Components.Sources.StaticText import StaticText
from Screens.HelpMenu import HelpableScreen
from Screens.Screen import Screen

from . import _, __version__


class MovieManagerAbout(Screen, HelpableScreen):
	"""Version, license and authors, looks like the information screens of the skin."""

	skin = """
	<screen name="MovieManagerAbout" position="center,center" size="980,570" resolution="1280,720">
		<widget name="information" position="10,10" size="e-20,e-70" font="Regular;20" split="1" colposition="240" dividechar="|"/>
		<widget source="key_red" render="Label" position="10,e-50" size="180,40" backgroundColor="key_red" font="Regular;20" foregroundColor="key_text" halign="center" valign="center"/>
	</screen>"""

	def __init__(self, session):
		Screen.__init__(self, session)
		HelpableScreen.__init__(self)
		self.skinName = ["MovieManagerAbout", "Information"]
		self.setTitle(_("About MovieManager"))
		if hasattr(self, "setImage"):  # not in openHDF
			self.setImage("MovieManager", "setup")
		self["key_red"] = StaticText(_("Close"))
		self["information"] = ScrollLabel(self.information())
		self["actions"] = HelpableActionMap(self, ["OkCancelActions", "ColorActions", "DirectionActions"],
			{
				"ok": (self.close, _("Close")),
				"cancel": (self.close, _("Close")),
				"red": (self.close, _("Close")),
				"up": (self["information"].pageUp, _("Move up a screen")),
				"down": (self["information"].pageDown, _("Move down a screen")),
				"left": (self["information"].pageUp, _("Move up a screen")),
				"right": (self["information"].pageDown, _("Move down a screen")),
			})

	def information(self):
		def line(title, text):
			return f"{title}:|{text}"

		def names(title, values):  # Every name has its own line, the title is only in front of the first one.
			return [line(title, values[0]), *(f"|{x}" for x in values[1:])]

		return "\n".join([
			_("Copy, move, rename and delete several recordings and media files at once."),
			"",
			line(_("Version"), __version__),
			line(_("License"), "GNU General Public License v2 (GPLv2)"),
			"",
			line(_("Author"), "ims"),
			*names(_("Contributors"), ["Rob van der Does, persianpros, Hains, Pr2, Huevos", "jbleyel, atvcaptain, Masta2002"]),
			*names(_("Translations"), [f"{_('Czech')}: ims", f"{_('Dutch')}: Rob van der Does", f"{_('French')}: Pr2", f"{_('German')}: Pike_Bishop", f"{_('Russian')}: Dimitrij"]),
			"",
			line(_("Source code"), "github.com/oe-alliance-plugins/MovieManager"),
			line(_("Original"), "github.com/ims21/MovieManager"),
			"",
			_("This is free software; you can redistribute it and/or modify it under the terms of the GNU General Public License. It is distributed without any warranty.")
		])
