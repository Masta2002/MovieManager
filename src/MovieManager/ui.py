#
#  Movie Manager - Plugin E2 for OpenPLi
#  by ims (c) 2018-2026 ims@openpli.org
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

from ast import literal_eval
import os

from enigma import eBackgroundFileEraser, eConsoleAppContainer, eServiceCenter, eServiceReference, eTimer, iPlayableService, iServiceInformation

from Components.ActionMap import ActionMap, HelpableActionMap
from Components.Button import Button
from Components.config import ConfigDirectory, ConfigInteger, ConfigLocations, ConfigSelection, ConfigSubsection, ConfigYesNo, config
from Components.Label import Label
from Components.MovieList import AUDIO_EXTENSIONS, DVD_EXTENSIONS, IMAGE_EXTENSIONS, MOVIE_EXTENSIONS, MovieList, StubInfo, moviePlayState, resetMoviePlayState
from Components.ServiceEventTracker import ServiceEventTracker
from Components.Sources.ServiceEvent import ServiceEvent
from Screens.ChoiceBox import ChoiceBox
from Screens.HelpMenu import HelpableScreen
from Screens.LocationBox import LocationBox, defaultInhibitDirs
from Screens.MessageBox import MessageBox
from Screens.MinuteInput import MinuteInput
from Screens.MovieSelection import buildMovieLocationList, copyServiceFiles, last_selected_dest, moveServiceFiles
from Screens.Screen import Screen
from Screens.Setup import Setup
from Screens.VirtualKeyBoard import VirtualKeyBoard
from Tools.BoundFunction import boundFunction
from Tools.CopyFiles import copyFiles, moveFiles
from Tools.Trashcan import createTrashFolder

from . import _, ngettext
from .files import fileSize, filesChanged, isRecording, localFreeSpace, renameTogether, sidecarFiles
from .listscreen import ListScreen
from .myselectionlist import MySelectionList, alphabeticSortKey

try:
	from Screens.InfoBarGenerics import delResumePoint
except ImportError:  # OpenViX and OpenBh keep the resume points in an object
	from Screens.InfoBarGenerics import resumePointsInstance
	delResumePoint = resumePointsInstance.delResumePoint

RECORDING_EXTENSIONS = frozenset((".ts",))

config.moviemanager = ConfigSubsection()
config.moviemanager.sensitive = ConfigYesNo(default=False)
config.moviemanager.search = ConfigSelection(default="begin", choices=[("begin", _("start title")), ("end", _("end title")), ("in", _("contains in title"))])
LENGTHS = [("0", _("No")), *((str(x), str(x)) for x in (*range(1, 11), 15, 20)), ("255", _("All"))]
config.moviemanager.length = ConfigSelection(default="3", choices=LENGTHS)
config.moviemanager.endlength = ConfigSelection(default="5", choices=LENGTHS)
config.moviemanager.add_bookmark = ConfigYesNo(default=False)
config.moviemanager.edit_bookmarks = ConfigYesNo(default=True)
config.moviemanager.manage_all = ConfigYesNo(default=False)
config.moviemanager.removepkl = ConfigYesNo(default=False)
config.moviemanager.duplicates = ConfigYesNo(default=False)
config.moviemanager.comma = ConfigInteger(default=1)
config.moviemanager.searchduplicates = ConfigSelection(default="5", choices=[
	("0", _("Up to 1st comma, marked in list"), _("Titles are compared using the text up to the first comma. Duplicates found are marked in the list.")),
	("1", _("Up to 2nd comma, marked in list"), _("Titles are compared using the text up to the second comma. Duplicates found are marked in the list.")),
	("2", _("Up to 3rd comma, marked in list"), _("Titles are compared using the text up to the third comma. Duplicates found are marked in the list.")),
	("3", _("Full title, marked in list"), _("Whole titles are compared. Duplicates found are marked in the list.")),
	("4", _("Up to 1st comma, filtered"), _("Titles are compared using the text up to the first comma. Only duplicates are displayed.")),
	("5", _("Up to 2nd comma, filtered"), _("Titles are compared using the text up to the second comma. Only duplicates are displayed.")),
	("6", _("Up to 3rd comma, filtered"), _("Titles are compared using the text up to the third comma. Only duplicates are displayed.")),
	("7", _("Full title, filtered"), _("Whole titles are compared. Only duplicates are displayed."))
])
config.moviemanager.subdirs = ConfigYesNo(default=False)
config.moviemanager.trashcans = ConfigYesNo(default=False)
config.moviemanager.selected_dirs = ConfigYesNo(default=False)
config.moviemanager.selected_dirs_subs = ConfigYesNo(default=False)
config.moviemanager.selected_dirs_list = ConfigLocations()
config.moviemanager.selected_dirs_text = ConfigDirectory(default=_("press OK"))
config.moviemanager.recordings = ConfigYesNo(default=True)
config.moviemanager.other_movies = ConfigYesNo(default=True)
config.moviemanager.pictures = ConfigYesNo(default=False)
config.moviemanager.audios = ConfigYesNo(default=False)
config.moviemanager.dvds = ConfigYesNo(default=False)
config.moviemanager.sort = ConfigSelection(default="0", choices=[
	("0", _("Original list"), _("Used 'Default' sorting in original lists. Lists are sorted one after another.")),
	("1", _("A-z sort"), ""),
	("2", _("Z-a sort"), ""),
	("3", _("Selected top"), _("Selected items are sorted at the beginning of the list.")),
	("4", _("Date - latest top"), ""),
	("5", _("Date - oldest top"), ""),
	("6", _("Size - smallest top"), ""),
	("7", _("Size - largest top"), ""),
	("8", _("Lists and content A-z"), _("Individual lists and content of individual lists are sorted alphabetically.")),
	("9", _("Original list - reversed"), _("Used 'Default' sorting in original lists. Lists are sorted one after another."))
])
config.moviemanager.position = ConfigYesNo(default=False)
config.moviemanager.refresh_bookmarks = ConfigYesNo(default=True)
config.moviemanager.csv_extended = ConfigYesNo(default=False)
config.moviemanager.csv_duration = ConfigSelection(default="hour", choices=[("no", _("No")), ("min", _("in minutes")), ("hour", _("in hours"))])
config.moviemanager.csv_date = ConfigSelection(default="date&time", choices=[("no", _("No")), ("date", _("date")), ("date&time", _("date and time"))])
config.moviemanager.csv_ds = ConfigSelection(default=",", choices=[(',', _("comma")), (".", _("dot"))])  # filesize decimal separator in csv
config.moviemanager.csv_servicename = ConfigYesNo(default=False)
config.moviemanager.units = ConfigSelection(default="MB", choices=[("no", _("No")), ("B", "B"), ("kB", "kB"), ("MB", "MB"), ("GB", "GB"), ("behind", _("behind the values"))])
config.moviemanager.csfdtype = ConfigSelection(default="CSFDLite", choices=[("CSFD", "CSFD"), ("CSFDLite", "CSFD Lite")])
config.moviemanager.csvtarget = ConfigDirectory(default="/tmp/")
config.moviemanager.move_to_trash = ConfigYesNo(default=True)
config.moviemanager.sidecars = ConfigYesNo(default=True)
config.moviemanager.move_selector = ConfigYesNo(default=False)
config.moviemanager.find_title_text = ConfigSelection(default="begin", choices=[("begin", _("start title")), ("in", _("contains in title"))])
config.moviemanager.around = ConfigYesNo(default=False)
config.moviemanager.bookmarks = ConfigLocations()
config.moviemanager.bookmarks_text = ConfigDirectory(default=_("press OK"))
cfg = config.moviemanager

PKLFILE = ".e2settings.pkl"
DISC_FOLDERS = ("AUDIO_TS", "BDMV", "VIDEO_TS")


def savedDirs(element):
	# All directories of a ConfigLocations, .value only has those that are mounted. Nothing is saved as long as it is the default.
	try:
		return list(literal_eval(element.saved_value) if element.saved_value else element.value)
	except (SyntaxError, ValueError):
		return []


def NAME(item):
	return item[0][0]


def ITEM(item):
	return item[0][1][0]


def SIZE(item):
	return item[0][1][1]


def LENGTH(item):
	return item[0][1][2].getLength(ITEM(item))


class MovieManagerChoiceBox(ChoiceBox):  # the ChoiceBox of OpenViX, OpenBh and openHDF has no MENU and INFO key
	def __init__(self, session, **kwargs):
		ChoiceBox.__init__(self, session, **kwargs)
		self["menuInfoActions"] = ActionMap(["MovieManagerActions"], {
			"menu": boundFunction(self.goKey, "menu"),
			"info": boundFunction(self.goKey, "info")
		}, -2)


class MovieManagerPlayerInfoBar(Screen):
	def __init__(self, session):
		Screen.__init__(self, session)
		self.skinName = "MoviePlayer"


class MovieManager(Screen, HelpableScreen):
	skin = """
	<screen name="MovieManagerList" position="center,center" size="980,620" resolution="1280,720" title="List of files">
		<widget name="config" position="10,10" size="e-20,420" scrollbarMode="showOnDemand"/>
		<eLabel position="10,438" size="e-20,1" backgroundColor="#00999999"/>
		<widget source="Service" render="Label" position="10,445" size="370,28" font="Regular;18" valign="center" noWrap="1">
			<convert type="MovieInfo">RecordServiceName</convert>
		</widget>
		<widget source="Service" render="Label" position="390,445" size="300,28" font="Regular;18" halign="center" valign="center">
			<convert type="ServiceTime">StartTime</convert>
			<convert type="ClockToText">Format:%a %d.%m.%Y, %H:%M</convert>
		</widget>
		<widget name="filesize" position="700,445" size="270,28" font="Regular;18" halign="right" valign="center"/>
		<eLabel position="10,480" size="e-20,1" backgroundColor="#00999999"/>
		<widget name="number" position="10,488" size="230,30" font="Regular;18" valign="center"/>
		<widget name="size" position="10,520" size="230,30" font="Regular;18" valign="center"/>
		<widget name="description" position="250,488" size="e-260,62" font="Regular;18" valign="center"/>
		<widget name="key_red" position="10,e-50" size="180,40" backgroundColor="key_red" font="Regular;20" foregroundColor="key_text" halign="center" valign="center"/>
		<widget name="key_green" position="200,e-50" size="180,40" backgroundColor="key_green" font="Regular;20" foregroundColor="key_text" halign="center" valign="center"/>
		<widget name="key_yellow" position="390,e-50" size="180,40" backgroundColor="key_yellow" font="Regular;20" foregroundColor="key_text" halign="center" valign="center"/>
		<widget name="key_blue" position="580,e-50" size="180,40" backgroundColor="key_blue" font="Regular;20" foregroundColor="key_text" halign="center" valign="center"/>
	</screen>"""

	SORTS = {  # value of cfg.sort: key of an item (name, (service, size, info, time), index, selected), reverse
		0: (lambda x: x[2], False),  # original lists
		1: (lambda x: alphabeticSortKey(x[0]), False),
		2: (lambda x: alphabeticSortKey(x[0]), True),
		3: (lambda x: x[3], True),  # selected top
		4: (lambda x: x[1][3], True),  # latest top
		5: (lambda x: x[1][3], False),
		6: (lambda x: x[1][1], False),  # smallest top
		7: (lambda x: x[1][1], True),
		8: (lambda x: (alphabeticSortKey(os.path.dirname(x[1][0].getPath())), alphabeticSortKey(x[0])), False),  # lists and their content
		9: (lambda x: x[2], True)
	}

	def __init__(self, session, service=None, parent=None):
		Screen.__init__(self, session, parent=parent)
		HelpableScreen.__init__(self)
		self.skinName = "MovieManagerList"  # Every image has an old "MovieManager" in skin_default.xml, it is not scaled and hides the skin above.
		self.current = service
		self.accross = False
		self.position = -1
		self.pklPaths = []
		self.playList = []
		self.played = False
		self.preview = False
		self.searchString = None
		self.container = eConsoleAppContainer()
		self.playingRef = self.session.nav.getCurrentlyPlayingServiceOrGroup()
		self.eventTracker = ServiceEventTracker(screen=self, eventmap={iPlayableService.evEOF: self.endOfFile})

		self["Service"] = ServiceEvent()
		self["description"] = Label(_("Use 'Menu' or 'Action' to select an operation. Mark multiple files with 'OK' or 'CH+/CH-'."))
		self["filesize"] = Label()
		self["size"] = Label()
		self["number"] = Label()
		self["key_red"] = Button(_("Cancel"))
		self["key_green"] = Button(_("Action"))
		self["key_yellow"] = Button(_("Sort list"))
		self["key_blue"] = Button(_("Inversion"))
		self.list = MySelectionList()
		self["config"] = self.list
		self.getData(config.movielist.last_videodir.value)

		self["OkCancelActions"] = HelpableActionMap(self, "OkCancelActions",
			{
			"cancel": (self.exit, _("Exit plugin")),
			"ok": (self.toggleSelection, _("Add or remove item of selection")),
			})
		self["CSFDRunActions"] = ActionMap(["CSFDRunActions"], {"csfd": self.csfd})  # can be defined in keytranslation.xml

		def skip(direction, element):
			text = _("Skip forward") if direction > 0 else _("Skip backward")
			return boundFunction(self.seekRelative, direction, element.value * 90000), text + _(" (%ss)") % element.value

		seek = config.seek
		self["MovieManagerActions"] = HelpableActionMap(self, "MovieManagerActions",
			{
			"menu": (self.selectAction, _("Select action")),
			"red": (self.exit, _("Exit plugin")),
			"green": (self.selectAction, _("Select action")),
			"yellow": (self.sortIndex, _("Sort list")),
			"blue": (self.toggleAllSelection, _("Invert selection")),
			"preview": (self.playPreview, _("Preview")),
			"stop": (self.stopPreview, _("Stop")),
			"seekFwd": skip(1, seek.selfdefined_46),
			"seekFwdManual": (self.seekFwdManual, _("Seek forward (enter time)")),
			"seekBack": skip(-1, seek.selfdefined_46),
			"seekBackManual": (self.seekBackManual, _("Seek backward (enter time)")),
			"groupSelect": (boundFunction(self.selectGroup, True), _("Group selection - add")),
			"groupUnselect": (boundFunction(self.selectGroup, False), _("Group selection - remove")),
			"text": (self.saveList, _("Save list to '%s'") % cfg.csvtarget.value),
			"info": (self.displayInfo, _("Current item info")),
			"seek_3": skip(1, seek.selfdefined_13),
			"seek_6": skip(1, seek.selfdefined_46),
			"seek_9": skip(1, seek.selfdefined_79),
			"seek_1": skip(-1, seek.selfdefined_13),
			"seek_4": skip(-1, seek.selfdefined_46),
			"seek_7": skip(-1, seek.selfdefined_79),
			"home": (self.firstItem, _("Go to first item")),
			"end": (self.lastItem, _("Go to last item")),
			"findnext": (self.find, _("Find file/next file")),
			"findprev": (self.findReversed, _("Find file/previous file")),
			}, -2)

		self.playerInfoBar = self.session.instantiateDialog(MovieManagerPlayerInfoBar)
		self.hidePlayerInfoBar = eTimer()
		self.hidePlayerInfoBar.callback.append(self.playerInfoBar.hide)

		self["config"].onSelectionChanged.append(self.setService)
		self.onShown.append(self.setService)
		self.onLayoutFinish.append(self.moveSelector)
		self.onClose.append(self.cleanup)

	def cleanup(self):
		self.hidePlayerInfoBar.stop()
		self.session.deleteDialog(self.playerInfoBar)

	def reloadSkin(self):
		# The skin is changed without a restart: a new list starts at the first item.
		self.position = self["config"].getSelectedIndex()
		Screen.reloadSkin(self)

	def validExtensions(self):
		groups = (
			(cfg.recordings, RECORDING_EXTENSIONS),
			(cfg.other_movies, MOVIE_EXTENSIONS - RECORDING_EXTENSIONS),
			(cfg.pictures, IMAGE_EXTENSIONS),
			(cfg.audios, AUDIO_EXTENSIONS),
			(cfg.dvds, DVD_EXTENSIONS)
		)
		return {x for element, extensions in groups if element.value for x in extensions} - {".m3u8"}

	def parseMovieList(self, records):
		"""The items (name, (service, size, info, time), index, selected) of the files that are selected in the options."""
		validExtensions = self.validExtensions()
		items = []
		for record in records:
			service, info = record[:2]
			path = service.getPath()
			if service.flags & eServiceReference.mustDescent or os.path.splitext(path)[1].lower() not in validExtensions:
				continue
			size = time = 0
			if info:
				# The size of a movie does not fit into the integer of getInfo.
				getSize = info.getInfo if isinstance(info, StubInfo) else info.getInfoObject
				size = max(getSize(service, iServiceInformation.sFileSize) or 0, 0) or fileSize(path)  # The meta file can be without a size.
				time = max(info.getInfo(service, iServiceInformation.sTimeCreate) or 0, 0)  # -1: not available
			name = (info and info.getName(service)) or os.path.basename(path)
			items.append((name, (service, size, info, time), len(items), False))
		return items

	def removeItems(self, items, sidecars=()):
		# Also from the backup, otherwise the search for duplicates brings the removed files back.
		indexes = {x[2] for x in items}
		indexes.update(x[2] for x in self.fullList if x[1][0].getPath() in sidecars)  # A picture of the movie can be in the list, too.
		self.fullList = [x for x in self.fullList if x[2] not in indexes]
		self.list.removeItems(indexes)

	def selectedItems(self):
		# The selected items or, without a selection, the current one.
		current = self["config"].getCurrent()
		return self.list.getSelectionsList() or ([current[0][:3]] if current else [])

	def findSidecars(self, items):
		"""{index of the item: the files that belong to it}. A selected picture is an item of its own."""
		if not cfg.sidecars.value:
			return {x[2]: [] for x in items}
		selected = {x[1][0].getPath() for x in items}
		listings = {}
		return {x[2]: [y for y in sidecarFiles(x[1][0].getPath(), listings) if y not in selected] for x in items}

	def recordingText(self, item):
		return _("'%s' is being recorded and was skipped.") % item[0]

	def showErrors(self, errors):
		if errors:
			self.session.open(MessageBox, "\n".join(list(dict.fromkeys(errors))[:5]), type=MessageBox.TYPE_ERROR, timeout=5)

	def transferSidecars(self, transfer, sidecars, dest):
		# In the background like the movie, existing files are not overwritten.
		pairs = [(x, os.path.join(dest, os.path.basename(x))) for x in sidecars]
		pairs = [x for x in pairs if not os.path.lexists(x[1])]
		if pairs:
			transfer(pairs, os.path.basename(pairs[0][0]))

	def firstItem(self):
		self["config"].moveToIndex(0)

	def lastItem(self):
		self["config"].moveToIndex(max(self.list.len() - 1, 0))

	def moveSelector(self):
		self["config"].moveToIndex(max(self.position, 0))
		self.setService()

	def seekFwdManual(self):
		self.session.openWithCallback(boundFunction(self.seekMinutes, 1), MinuteInput)

	def seekBackManual(self):
		self.session.openWithCallback(boundFunction(self.seekMinutes, -1), MinuteInput)

	def seekMinutes(self, direction, minutes):
		if minutes:
			self.seekRelative(direction, minutes * 60 * 90000)

	def seekRelative(self, direction, amount):
		seekable = self.getSeek()
		if seekable is None:
			return
		self.controlPlayerInfoBar(True)
		seekable.seekRelative(direction, amount)

	def getSeek(self):
		service = self.session.nav.getCurrentService()
		if service is None:
			return None
		seek = service.seek()
		if seek is None or not seek.isCurrentlySeekable():
			return None
		return seek

	def playPreview(self):
		item = self["config"].getCurrent()
		if self.played or not item:
			return
		path = ITEM(item).getPath()
		if os.path.splitext(path)[1].lower() not in IMAGE_EXTENSIONS:
			self.session.nav.playService(ITEM(item))
			self.preview = True
			return
		try:
			from Plugins.Extensions.PicturePlayer import ui
		except ImportError as err:
			print(f"[MovieManager] cannot display '{path}': {err}")
			return
		self.session.open(ui.Pic_Full_View, [((path, False), None)], 0, path)

	def stopPreview(self):
		if self.played:
			self.exit()
		elif self.preview:
			self.session.nav.playService(self.playingRef)
			self.preview = False

	def find(self, reverse=False):
		if self.searchString:
			self.findNextFile(reverse)
		else:
			self.findFirstFile()

	def findReversed(self):
		self.find(True)

	def findFirstFile(self):
		self.searchString = None
		title = _("Type several first characters in title and press Enter:") if cfg.find_title_text.value == "begin" else _("Type part of the text in title and press Enter:")
		self.session.openWithCallback(self.lookingForItem, VirtualKeyBoard, title=title, text="")

	def lookingForItem(self, searchString=None):
		if searchString:
			if self.moveToMatch(searchString, range(self.list.len())):
				self.searchString = searchString
			else:
				self.session.open(MessageBox, _("File was not found..."), type=MessageBox.TYPE_INFO, timeout=3)

	def findNextFile(self, reverse=False):
		current = self["config"].getSelectedIndex()
		before, after = range(current), range(current + 1, self.list.len())
		if reverse:
			before, after = after[::-1], before[::-1]
		if not self.moveToMatch(self.searchString, (*after, *(before if cfg.around.value else ()))):
			# Not modal and closed by its own timer, the search can go on at once.
			self.session.instantiateDialog(MovieManagerNonModalMessageBoxDialog, text=_("No next file was found...")).show()

	def moveToMatch(self, searchString, positions):
		for position in positions:
			if self.findItem(self.list.list[position], searchString, cfg.find_title_text.value):
				self["config"].moveToIndex(position)
				return True
		return False

	def findItem(self, item, string, searchtype):
		name = NAME(item)
		if not cfg.sensitive.value:
			name, string = name.lower(), string.lower()
		if searchtype == "begin":
			return name.startswith(string)
		if searchtype == "end":
			return name.endswith(string)
		return string in name

	def selectGroup(self, mark=True):
		if self.played:
			self.controlPlayerInfoBar()
			return
		where = {"begin": _("starts with..."), "end": _("ends with...")}.get(cfg.search.value, _("contains..."))
		title = (_("Add to selection (%s)") if mark else _("Remove from selection (%s)")) % where
		length = int({"begin": cfg.length, "end": cfg.endlength}[cfg.search.value].value) if cfg.search.value in ("begin", "end") else 0
		item = self["config"].getCurrent()
		name = ""
		if item and length:
			name = NAME(item)[:length] if cfg.search.value == "begin" else NAME(item)[-length:]
			title += f"{10 * ' '}{length}"
		self.session.openWithCallback(boundFunction(self.changeItems, mark), VirtualKeyBoard, title=title, text=name)

	def changeItems(self, mark, searchString=None):
		if searchString:
			self.list.setSelected({x[0][2] for x in self.list.list if self.findItem(x, searchString, cfg.search.value)}, mark)
		self.displaySelectionPars()

	def selectAction(self):
		if self.played:
			self.controlPlayerInfoBar()
			return
		menu = []
		keys = []

		def add(key, text, number, description=""):
			menu.append((text, number, description))
			keys.append(key or "dummy")

		add("5", _("Copy to..."), 5, _("Copy current file or selected file(s) to directory."))
		add("6", _("Move to..."), 6, _("Move current file or selected file(s) to directory."))
		if not self.accross:
			note = _("\n\nNote: it is not available with '%s'") % _("Manage files in active bookmarks...")
			add("2", _("Rename"), 2, _("Rename current file.") + note)
			add("", _("Rename with string replacement"), 3, _("Replace string in selected files. Useful e.g. for changing numbering format of episodes.") + note)
		if callable(getattr(self.parent, "createDirCallback", None)):
			add("7", _("Create directory"), 7, _("Create new directory in current directory."))
		if config.usage.setup_level.index == 2:
			add("8", _("Delete"), 8, _("Delete current file or selected file(s)."))
		if cfg.edit_bookmarks.value:
			add("", _("Edit bookmarks..."), 10, _("Display all existing bookmarks in box. Unwanted or unnecessary bookmarks can be removed or edited."))
		add("", _("Reset playback position"), 15, _("Reset playback position for all marked files in movielist."))
		if self.list.getSelectionsList():
			add("green", _("Play selected..."), 30, _("Playback all selected files."))
		elif self["config"].getCurrent():
			add("green", _("Play"), 30, _("Playback current file."))
		add("yellow", _("Sort by..."), 17, _("Set sort type for current movielist."))
		if cfg.manage_all.value:
			add("", _("Update valid bookmarks"), 19, _("Update bookmarks depending on the current mount points. If the drives are sleeping, it takes some time before they wake up."))
			add("red", _("Manage files in active bookmarks..."), 18, _("Create a movie list from all active bookmarks and selected directories. Please be patient, it takes some time. In 'Options...' it can be limited to some file types and subdirectories can be included."))
		add("", _("Use sync"), 40)
		add("blue", _("Save list"), 50, _("Save current movielist to '%s' directory as '.csv' file.") % cfg.csvtarget.value)
		if cfg.duplicates.value:
			add("", _("Show duplicates in CSV file"), 51, _("Look for duplicate movie names in an existing csv file."))
		add("0", _("Show duplicates in list"), 52, _("Look for duplicate movie names in the current list."))
		if cfg.removepkl.value and self.pklPaths:
			add("", _("Remove local directory setting..."), 60, _("Remove local setting '.e2settings.pkl' in selected directories."))
		add("", _("Find file"), 55, _("Search for a file in the list. When it is found, the selector is moved to it. In the list, key '0' searches the next file forward and key '8' the next file backward."))
		add("menu", _("Options..."), 20)
		add("info", _("About MovieManager"), 70, _("Version, license and authors."))
		self.session.openWithCallback(self.menuCallback, MovieManagerChoiceBox, title=_("Select operation:"), list=menu, keys=keys, skin_name="MovieManagerChoiceBox")

	def menuCallback(self, choice):
		if choice is None:
			return
		{
			2: self.renameItem,
			3: self.replaceStringInFilenames,
			5: self.copySelected,
			6: self.moveSelected,
			7: self.createDir,
			8: self.deleteSelected,
			10: self.openBookmarks,
			15: self.resetSelected,
			17: self.selectSortby,
			18: self.manageBookmarks,
			19: config.movielist.videodirs.load,
			20: self.openOptions,
			30: self.playSelected,
			40: self.syncDisk,
			50: self.saveList,
			51: self.openCsvDuplicates,
			52: self.selectSearchDuplicates,
			55: self.findFirstFile,
			60: self.openPklManager,
			70: self.openAbout,
		}[choice[1]]()

	def openBookmarks(self):
		self.session.open(MovieManagerEditBookmarks)

	def manageBookmarks(self):
		if cfg.refresh_bookmarks.value:
			print("[MovieManager] reload bookmarks")
			config.movielist.videodirs.load()
			print("[MovieManager] bookmarks reloaded")
		self.accross = cfg.manage_all.value
		self.getData()

	def openOptions(self):
		def optionsClosed(*_result):
			after = self.getCfgStatus()
			if before != after:
				self.accross = self.accross and cfg.manage_all.value
				self.getData(None if self.accross else config.movielist.last_videodir.value)
			self.displaySelectionPars()
		before = self.getCfgStatus()
		self.session.openWithCallback(optionsClosed, MovieManagerCfg)

	def syncDisk(self):
		if self.container.execute("sync"):
			print("[MovieManager] failed to execute sync")

	def openCsvDuplicates(self):
		from .csvlist import latestCsv
		filename = latestCsv(cfg.csvtarget.value)
		if filename is None:
			self.session.open(MessageBox, _("The CSV file does not exist or the path is not set correctly!"), type=MessageBox.TYPE_ERROR, timeout=5)
		else:
			from .duplicates import duplicatesList
			self.session.open(duplicatesList, filename)

	def openPklManager(self):
		from .pklmanager import pklMovieManager
		self.session.open(pklMovieManager, self.pklPaths)

	def openAbout(self):
		from .about import MovieManagerAbout
		self.session.open(MovieManagerAbout)

	def createDir(self):
		self.session.openWithCallback(self.parent.createDirCallback, VirtualKeyBoard,
			title=_("New directory name in '%s'") % config.movielist.last_videodir.value, text="")

	def getCfgStatus(self):
		# The list must be read again if one of them is changed.
		return [x.value for x in (cfg.subdirs, cfg.other_movies, cfg.audios, cfg.pictures, cfg.dvds, cfg.manage_all, cfg.recordings, cfg.trashcans, cfg.selected_dirs, cfg.selected_dirs_subs)]

	def saveList(self):
		from .csvlist import csvFilename, writeCsv
		text = ""
		path = cfg.csvtarget.value
		if not os.path.isdir(path):
			text = _("Set path '%s' is invalid!") % path + "\n"
			path = "/tmp/"
		filename = csvFilename(path)
		try:
			writeCsv(filename, [x[0] for x in self.list.list], cfg, self.convertSize)
		except OSError as err:
			self.session.open(MessageBox, _("Error") + "\n" + str(err), type=MessageBox.TYPE_ERROR, timeout=5)
			return
		text += _("List was saved to '%s'") % filename
		self.session.open(MessageBox, text, type=MessageBox.TYPE_INFO, timeout=10 if path != cfg.csvtarget.value else 5)

	def selectSortby(self):
		self.selectChoice(self.sortbyCallback, _("Sort list:"), cfg.sort)

	def selectChoice(self, callback, title, element):
		choices = [(text, value, description) for value, text, description in element.choices.choices]
		self.session.openWithCallback(callback, ChoiceBox, title=title, list=choices, selection=int(element.value))

	def sortbyCallback(self, choice):
		if choice:
			self.sortList(int(choice[1]))

	def selectSearchDuplicates(self):
		self.selectChoice(self.duplicatesCallback, _("Duplicate detection and display mode:"), cfg.searchduplicates)

	def duplicatesCallback(self, choice):
		if not choice:
			return
		cfg.searchduplicates.value = choice[1]
		cfg.searchduplicates.save()
		mode, comma_index = divmod(int(choice[1]), 4)  # 0 - 3 marked, 4 - 7 filtered, each with the 1st - 3rd comma or the whole title
		self.markDuplicatesInList(bool(mode), comma_index)

	def markDuplicatesInList(self, mode=False, comma_index=1):
		if self.list.len() < len(self.fullList) or self.list.details:
			self.list.setItems(self.fullList)
			self.sortList(int(cfg.sort.value))
		if mode:
			self.list.keepOnlyDuplicates(comma_index, self.duplicateDetails)
			self.firstItem()
		else:
			self.list.markDuplicates(comma_index)
		self.displaySelectionPars()

	def duplicateDetails(self, value):
		# In front of the title, so that the better one of two recordings can be kept.
		from .csvlist import dateText, durationText
		service, size, info, time = value
		return "  ".join(x for x in (dateText(time, "%d.%m.%Y"), durationText(service, info), self.convertSize(size)) if x)

	def fileExtension(self, item):
		# The name of a file without a meta file is the file name, its extension must not get lost.
		path = item[1][0].getPath()
		if os.path.isfile(path + ".meta") or not os.path.isfile(path):
			return ""
		return os.path.splitext(path)[1]

	def baseName(self, item):
		extension = self.fileExtension(item)
		name = item[0]
		return name[:-len(extension)] if extension and name.lower().endswith(extension.lower()) else name

	def renameItem(self):
		current = self["config"].getCurrent()
		if current:
			item = current[0]  # item ... (name, (service, size, info, time), index, status)
			self.session.openWithCallback(boundFunction(self.renameCallback, item), VirtualKeyBoard, title=_("Rename"), text=self.baseName(item))

	def renameFile(self, item, name):
		"""Rename one item, name is without the extension. True if the list must be read again."""
		def setTitle(meta):
			# Bytes that are not UTF-8 (old recordings) are written back unchanged.
			with open(meta, "r+", encoding="utf-8", errors="surrogateescape") as metafile:
				sid = metafile.readline()
				metafile.readline()  # the old title
				rest = metafile.read()
				metafile.seek(0)
				metafile.write(f"{sid}{name}\n{rest}")
				metafile.truncate()

		name = name.replace("\n", " ").strip()
		if not name:
			return False
		path = item[1][0].getPath().rstrip("/")
		if os.path.isfile(path + ".meta"):
			setTitle(path + ".meta")
			self.list.changeItem(item[2], name, item[1])
			self.fullList = [(name, *x[1:]) if x[2] == item[2] else x for x in self.fullList]
			filesChanged([path])
			return False
		newpath = os.path.join(os.path.dirname(path), name.replace("/", "-") + self.fileExtension(item))
		if newpath == path:
			return False
		print("[MovieManager] rename", path, "to", newpath)
		renameTogether(path, newpath, self.findSidecars([item])[item[2]])
		filesChanged([path, newpath])
		return True

	def renameFiles(self, files):
		index = self["config"].getSelectedIndex()
		reload = False
		errors = []
		for item, name in files:
			if isRecording(item[1][0].getPath()):
				errors.append(self.recordingText(item))
				continue
			try:
				reload = self.renameFile(item, name) or reload
			except FileExistsError:
				errors.append(_("The path %s already exists.") % name)
			except (OSError, ValueError) as err:
				print(f"[MovieManager] cannot rename '{item[0]}': {err}")
				errors.append(f"{_('Error')}\n{err}")
		if reload:
			self.getData(config.movielist.last_videodir.value)
		self["config"].moveToIndex(index)
		self.displaySelectionPars()
		self.showErrors(errors)

	def renameCallback(self, item, name):
		if name:
			self.renameFiles([(item, name)])

	def replaceStringInFilenames(self):
		def inputStringCallback(inputString):
			if inputString:
				def outputStringCallback(outputString):
					if outputString is not None:  # An empty text removes the string.
						self.replaceStringInSelectedItems(inputString, outputString)
				self.session.openWithCallback(outputStringCallback, VirtualKeyBoard, title=_("Enter string for replacement '%s' in selected filenames:") % inputString, text="(0")
		self.session.openWithCallback(inputStringCallback, VirtualKeyBoard, title=_("Enter string for replacement in selected filenames:"), text="(")

	def replaceStringInSelectedItems(self, inputString, outputString):
		names = [(item, self.baseName(item)) for item in self.selectedItems()]
		self.renameFiles([(item, name.replace(inputString, outputString)) for item, name in names if inputString in name])

	def findDirectories(self, root):
		for path, dirs, _files in os.walk(root):
			# The directories in a DVD, a Blu-ray or the trash can are not read at all.
			dirs[:] = sorted(x for x in dirs if x not in DISC_FOLDERS and (cfg.trashcans.value or x != ".Trash"))
			yield os.path.join(path, "")

	def readFiles(self, current_dir=None):
		if current_dir:
			roots = [(current_dir, cfg.subdirs.value)]
		else:
			roots = [(x, cfg.subdirs.value) for x in savedDirs(config.movielist.videodirs)]
			if not cfg.subdirs.value and cfg.selected_dirs.value:
				roots += [(x, cfg.selected_dirs_subs.value) for x in savedDirs(cfg.selected_dirs_list)]
		files = []
		done = set()
		reader = MovieList(None, sort_type=MovieList.SORT_GROUPWISE)
		for root, subdirs in roots:
			for path in self.findDirectories(root) if subdirs else [os.path.join(root, "")]:
				directory = os.path.realpath(path)
				if directory in done:
					continue  # Bookmarks can overlap, a file must not be in the list twice.
				done.add(directory)
				if os.path.exists(os.path.join(path, PKLFILE)):
					self.pklPaths.append(path.rstrip("/"))
				ref = eServiceReference("2:0:1:0:0:0:0:0:0:0:" + path.replace(":", "%3a"))
				if cfg.pictures.value:
					ref.setName("16384:jpg 16384:jpeg 16384:png 16384:gif 16384:bmp 16384:svg")
				reader.load(ref, [])  # Not reload(): it connects the list with itself, the memory would never be released.
				files += reader
		print(f"[MovieManager] {len(files)} entries in {len(done)} directories")
		return files

	def getData(self, current_dir=None):
		current = self["config"].getCurrent()
		if current:
			self.current = ITEM(current)
		self.pklPaths = []
		self.fullList = self.parseMovieList(self.readFiles(current_dir))  # In the original order, also used after a filtered list of duplicates.
		self.list.setItems(self.fullList)
		self.sortList(int(cfg.sort.value))
		self.position = -1
		if cfg.position.value and self.current:
			path = self.current.getPath()
			self.position = next((position for position, x in enumerate(self.list.list) if ITEM(x).getPath() == path), -1)
		self["config"].moveToIndex(max(self.position, 0))
		self.setService()

	def toggleAllSelection(self):
		if self.played:
			self.controlPlayerInfoBar()
			return
		self.list.toggleAllSelection()
		self.displaySelectionPars()

	def toggleSelection(self):
		if self.played:
			self.controlPlayerInfoBar()
			return
		self.list.toggleSelection()
		self.displaySelectionPars()
		if cfg.move_selector.value:
			self["config"].moveToIndex(min(self["config"].getSelectedIndex() + 1, max(self.list.len() - 1, 0)))

	def displaySelectionPars(self):
		items = self.list.getSelectionsList()
		self["number"].setText(_("Selected: %s") % len(items) if items else "")
		self["size"].setText(_("Size: %s") % self.convertSize(sum(x[1][1] for x in items)) if items else "")

	def setService(self):
		item = self["config"].getCurrent()
		self["Service"].newService(ITEM(item) if item else None)
		self["filesize"].setText(self.convertSize(SIZE(item)) if item else "")
		if item:
			directory = os.path.dirname(ITEM(item).getPath()) if self.accross or cfg.subdirs.value else config.movielist.last_videodir.value
			self.setTitle(f"{_('List of files')}:  {directory}")
		else:
			self.setTitle(_("List of files is empty. Try to change the filter in the options."))

	def displayInfo(self):
		item = self["config"].getCurrent()
		if item:
			self.session.open(MovieManagerFileInfo, item, self.getLastPlayedPosition(item), self.convertSize(SIZE(item)))

	def getLastPlayedPosition(self, item):
		position = moviePlayState(f"{ITEM(item).getPath()}.cuts", ITEM(item), LENGTH(item))
		return f"{position}%" if position else ""

	def sortIndex(self):
		if self.played:
			self.controlPlayerInfoBar()
			return
		self.selectSortby()

	def sortList(self, sort):
		cfg.sort.value = str(sort)
		current = self["config"].getCurrent()
		self.list.sortItems(*self.SORTS[sort])
		if current:
			index = current[0][2]
			self["config"].moveToIndex(next((position for position, x in enumerate(self.list.list) if x[0][2] == index), 0))

	def playSelected(self):
		self.playList = [x[1][0] for x in self.selectedItems()]
		if self.playList:
			self.preview = False
			self.hideScreen()
			self.playListItem()

	def playListItem(self):
		while self.playList:
			item = self.playList.pop(0)
			ext = os.path.splitext(item.getPath())[1].lower()
			if ext not in IMAGE_EXTENSIONS and ext not in DVD_EXTENSIONS:
				self.session.nav.playService(item)
				return
		self.showScreen()  # Pictures and DVD images are skipped, nothing is left to play.

	def showPlayerInfobar(self):
		if not self.preview:
			self.playerInfoBar.show()
			self.hidePlayerInfoBar.start(5000, True)

	def controlPlayerInfoBar(self, seek=False):
		if self.playerInfoBar.shown and not seek:
			self.playerInfoBar.hide()
		else:
			self.showPlayerInfobar()

	def hideScreen(self):
		self.hide()
		self.showPlayerInfobar()
		self.played = True

	def showScreen(self):
		self.playerInfoBar.hide()
		self.show()
		self.session.nav.playService(self.playingRef)
		self.played = False

	def endOfFile(self):
		if self.played:
			self.playListItem()  # Without a next file the list is shown again.
		else:
			self.stopPreview()

	def moveToTrash(self, item, sidecars):
		"""Returns: moved, is already a file in the trash can, the trash can has a file with this name."""
		service = item[1][0]
		path = os.path.realpath(service.getPath())
		try:
			trash = createTrashFolder(path)
			if not trash:
				print(f"[MovieManager] no trash can for '{path}'")
				return False, False, False
			if path.startswith(os.path.join(trash, "")):
				return False, True, False  # The plugin does not remove files from the trash can.
			if os.path.lexists(os.path.join(trash, os.path.basename(path))):
				print(f"[MovieManager] the trash can already has '{path}'")
				return False, False, True
			moveServiceFiles(service, trash, item[0], allowCopy=False)
			self.transferSidecars(moveFiles, sidecars, trash)
			filesChanged([os.path.join(trash, os.path.basename(path))])
		except (OSError, ValueError) as err:
			print(f"[MovieManager] cannot move '{path}' to the trash can: {err}")
			return False, False, False
		return True, False, False

	def useTrash(self):
		return cfg.move_to_trash.value and config.usage.movielist_trashcan.value

	def deleteSelected(self):
		data = self.selectedItems()
		selected = len(data)
		if not selected:
			return

		def confirmed(choice):
			if choice:
				msg = ngettext("The trash can is not used, the file cannot be restored!\nDo you want to continue and delete %s selected file?",
						"The trash can is not used, the files cannot be restored!\nDo you want to continue and delete %s selected files?",
						selected) % selected
				self.session.openWithCallback(self.delete, MessageBox, msg, type=MessageBox.TYPE_YESNO, default=False)

		text = ngettext("Are you sure you want to delete %s selected file?", "Are you sure you want to delete %s selected files?", selected) % selected
		count = sum(len(x) for x in self.findSidecars(data).values())
		if count:
			text += "\n" + ngettext(" - with %s file that belongs to it (subtitle, picture, text)", " - with %s files that belong to them (subtitles, pictures, texts)", count) % count
		if self.useTrash() and cfg.trashcans.value:
			text += "\n" + _(" - items placed in trash can will not be deleted")
		self.session.openWithCallback(self.delete if self.useTrash() else confirmed, MessageBox, text, type=MessageBox.TYPE_YESNO, default=False)

	def delete(self, choice):
		data = self.selectedItems()
		if not choice or not data:
			return
		sidecars = self.findSidecars(data)
		done = []
		failed = []
		trash = exists = recording = 0
		for item in data:  # item ... (name, (service, size, info, time), index)
			if isRecording(item[1][0].getPath()):
				recording += 1
				continue
			if self.useTrash():
				deleted, inTrash, exist = self.moveToTrash(item, sidecars[item[2]])
				trash += inTrash
				exists += exist
			else:
				deleted = self.deleteForever(item, sidecars[item[2]])
				inTrash = exist = False
			if deleted:
				done.append(item)
				delResumePoint(item[1][0])
			elif not inTrash and not exist:
				failed.append(item[0])
		self.finished(done, sidecars)
		text = ngettext("Successfully deleted %(count)s file of %(total)s", "Successfully deleted %(count)s files of %(total)s", len(done)) % {"count": len(done), "total": len(data)}
		if failed:
			text += "\n".join(["", _("Delete failed!"), *failed[:5]])
		if recording:
			text += "\n" + ngettext("( %s running recording was not deleted )", "( %s running recordings were not deleted )", recording) % recording
		if trash:
			text += "\n" + ngettext("( %s item in trash can was not deleted )", "( %s items in trash can were not deleted )", trash) % trash
		if exists:
			text += "\n" + ngettext("( %s item already exists in the trash can, so it cannot be deleted. )", "( %s items already exist in the trash can, so they cannot be deleted. )", exists) % exists
		self.session.openWithCallback(self.exitEmpty, MessageBox, text, type=MessageBox.TYPE_INFO, timeout=10)

	def finished(self, items, sidecars):
		# The files of the items are gone.
		files = {y for x in items for y in sidecars[x[2]]}
		if items:
			filesChanged([x[1][0].getPath() for x in items])
		self.removeItems(items, files)
		self.displaySelectionPars()
		self.setService()

	def exitEmpty(self, *_result):
		# Only when no message is open: a screen below another one must not be closed.
		if not self.list.len():
			self.exit()

	def deleteForever(self, item, sidecars):
		service = item[1][0]
		eraser = eBackgroundFileEraser.getInstance()
		offline = eServiceCenter.getInstance().offlineOperations(service)
		if offline is None:
			eraser.erase(os.path.realpath(service.getPath()))
		elif offline.deleteFromDisk(0):
			return False
		for name in sidecars:
			if os.path.isfile(name):
				eraser.erase(name)
		return True

	def copySelected(self):
		if self["config"].getCurrent():
			self.selectMovieLocation(title=_("Select destination to copy selected files..."), callback=self.gotCopyMovieDest)

	def gotCopyMovieDest(self, dest):
		if dest:
			done, _sidecars, errors = self.transferItems(dest, copyServiceFiles, copyFiles)
			self.list.setSelected({x[2] for x in done}, False)
			self.displaySelectionPars()
			self.showErrors(errors)

	def moveSelected(self):
		if self["config"].getCurrent():
			self.selectMovieLocation(title=_("Select destination to move selected files..."), callback=self.gotMoveMovieDest)

	def gotMoveMovieDest(self, dest):
		if dest:
			done, sidecars, errors = self.transferItems(dest, moveServiceFiles, moveFiles)
			self.finished(done, sidecars)
			self.showErrors(errors)
			if not errors:
				self.exitEmpty()

	def transferItems(self, dest, transferService, transferFiles):
		"""Copy or move the selected items. Returns: the transferred items, the files that belong to them, errors."""
		move = transferFiles is moveFiles
		data = self.selectedItems()
		sidecars = self.findSidecars(data)
		# Nothing is copied when a file is moved on the same device. A list with bookmarks can have several devices.
		size = sum(x[1][1] for x in data if not (move and self.isSameDevice(os.path.dirname(x[1][0].getPath()), dest)))
		done = []
		errors = []
		if size:
			try:
				freeSpace = self.freeSpace(dest)
			except OSError as err:
				return done, sidecars, [str(err)]
			if freeSpace <= size:
				return done, sidecars, [_("Destination '%s' has only %s free space!") % (dest, self.convertSize(freeSpace) or "0")]
		for item in data:  # item ... (name, (service, size, info, time), index)
			path = item[1][0].getPath().rstrip("/")
			target = os.path.join(dest, os.path.basename(path))
			if os.path.dirname(path) == dest:
				errors.append(_("Same source and target directory!"))
			elif os.path.lexists(target):  # enigma2 copies and moves with "-f", an existing file would be overwritten.
				errors.append(_("The path %s already exists.") % target)
			elif move and isRecording(path):
				errors.append(self.recordingText(item))
			else:
				try:
					transferService(item[1][0], dest, item[0])
				except OSError as err:
					errors.append(str(err))
					continue
				self.transferSidecars(transferFiles, sidecars[item[2]], dest)
				filesChanged([target])
				done.append(item)
		return done, sidecars, errors

	def isSameDevice(self, src, dest):
		try:
			return os.stat(src).st_dev == os.stat(dest).st_dev
		except OSError:
			return False

	def freeSpace(self, path):
		dev = os.statvfs(path)
		return dev.f_bavail * dev.f_frsize

	def resetSelected(self):
		items = self.selectedItems()
		for item in items:
			resetMoviePlayState(f"{item[1][0].getPath()}.cuts", item[1][0])
		self.list.setSelected({x[2] for x in items}, False)
		self.displaySelectionPars()

	def exit(self):
		if self.played:
			def confirmExit(choice):
				if choice:
					self.showScreen()
			self.session.openWithCallback(confirmExit, MessageBox, _("Close playback?"), skin_name="MessageBoxSimple")
			return
		self.session.nav.playService(self.playingRef)
		cfg.sort.save()
		reloadList = getattr(self.parent, "reloadList", None)
		if not callable(reloadList):
			# EMC opens plugins from its menu and caches the underlying movie list.
			reloadList = getattr(getattr(self.parent, "mselection", None), "reloadListWithoutCache", None)
		self.close()
		if callable(reloadList):
			reloadList()

	def selectMovieLocation(self, title, callback):
		locations = [(x, x) for x in map(os.path.normpath, cfg.bookmarks.value)]
		buildMovieLocationList(locations)
		locations = {path: text for text, path in locations}  # Every directory once.
		space = localFreeSpace(locations)
		choices = [(f"({_('Other')}...)", None)]
		choices += [(f"{text}  ({_('%s free') % self.convertSize(space[path])})" if space.get(path) else text, path) for path, text in locations.items()]
		self.onMovieSelected = callback
		self.movieSelectTitle = title
		self.session.openWithCallback(self.gotMovieLocation, ChoiceBox, title=title, list=choices)

	def gotMovieLocation(self, choice):
		if not choice:
			# cancelled
			self.onMovieSelected(None)
			del self.onMovieSelected
			return
		if isinstance(choice, tuple):
			if choice[1] is None:
				# Display full browser, which returns string
				self.session.openWithCallback(self.gotMovieLocation, MyMovieLocationBox, self.movieSelectTitle, config.movielist.last_videodir.value)
				return
			choice = choice[1]
		choice = os.path.normpath(choice)

		self.rememberMovieLocation(choice)
		self.onMovieSelected(choice)
		del self.onMovieSelected

	def rememberMovieLocation(self, where):
		last_selected_dest[:] = [where, *(x for x in last_selected_dest if x != where)][:5]

	def convertSize(self, filesize):
		if filesize:
			if filesize >= 107374182400:  # 100 GB
				return _("%.0f GB") % (filesize / 1073741824)
			if filesize >= 1073741824:
				return _("%.2f GB") % (filesize / 1073741824)
			if filesize >= 1048576:
				return _("%.0f MB") % (filesize / 1048576)
			if filesize >= 1024:
				return _("%.0f kB") % (filesize / 1024)
			return _("%d B") % filesize
		return ""

	def csfd(self):
		try:
			if cfg.csfdtype.value == "CSFD":
				from Plugins.Extensions.CSFD.plugin import CSFD
			else:
				from Plugins.Extensions.CSFDLite.plugin import CSFDLite as CSFD
		except ImportError:
			self.session.open(MessageBox, _("The %s plugin is not installed!\nPlease install it.") % cfg.csfdtype.value, type=MessageBox.TYPE_INFO, timeout=5)
			return
		event = self["config"].getCurrent()
		if event:
			self.session.open(CSFD, event[0][0])


def MyMovieLocationBox(session, text, currDir):
	config.movielist.videodirs.load()
	return LocationBox(session, text=text, currDir=currDir, bookmarks=config.movielist.videodirs, autoAdd=cfg.add_bookmark.value, editDir=True, inhibitDirs=defaultInhibitDirs)


class MovieManagerCfg(Setup):
	def __init__(self, session):
		Setup.__init__(self, session, setup="MovieManager")
		self.setTitle(f"{_('MovieManager')} - {_('Options')}")

	def createSetup(self):  # Also called after a change of a value.
		current = self["config"].getCurrent()
		self.list = []

		def add(*entry):
			self.list.append(entry)

		dx = 4 * " "
		dx2 = 8 * " "
		note = "\n" + _("(Note: change will cancel all selections.)")
		add(_("Search in group selection by"), cfg.search, _("You can set what the group selection uses: the start of the title, the end of the title or a text in the title."))
		if cfg.search.value == "begin":
			add(_("Pre-fill first 'n' filename chars to virtual keyboard"), cfg.length, _("You can set the number of letters from the beginning of the current file name as the text pre-filled into virtual keyboard for easier input via group selection. For 'group selection' use 'CH+/CH-' buttons."))
		elif cfg.search.value == "end":
			add(_("Pre-fill last 'n' filename chars to virtual keyboard"), cfg.endlength, _("You can set the number of letters from the end of the current file name as the text pre-filled into virtual keyboard for easier input via group selection. For 'group selection' use 'CH+/CH-' buttons."))
		add(_("Compare case sensitive"), cfg.sensitive, _("Sets whether to distinguish between upper case and lower case for searching."))
		add(_("Use target directory as bookmark"), cfg.add_bookmark, _("Set 'yes' if you want to add target directories to the bookmarks."))
		add(_("Enable 'Edit bookmark...'"), cfg.edit_bookmarks, _("Enable the menu item to edit bookmarks."))
		add(_("Enable 'Remove local directory setting...'"), cfg.removepkl, _("Enable the menu item to delete local directory settings. It depends on the directories shown in the list."))
		add(_("Enable 'Show duplicates'"), cfg.duplicates, _("Enable the menu item to look for duplicate movie names in an existing csv file."))
		add(_("Enable 'Manage files in active bookmarks...'"), cfg.manage_all, _("Enable the menu item to manage the movies in all active bookmarks as one list.") + note)
		if cfg.manage_all.value and not cfg.subdirs.value:
			add(dx + _("Including selected directories"), cfg.selected_dirs, _("Items from the selected directories are added to the list created with 'Manage files in active bookmarks...', too.") + note)
			if cfg.selected_dirs.value:
				add(dx2 + _("Directories list"), cfg.selected_dirs_text, _("Press 'OK' and select directories as bookmarks."))
				add(dx2 + _("Including subdirectories"), cfg.selected_dirs_subs, _("Items from subdirectories of the selected directories are added to the list, too.") + note)
		add(_("Including subdirectories"), cfg.subdirs, _("If enabled, subdirectories are used, too (it will take longer).") + note)
		if cfg.subdirs.value:
			add(dx + _("Include trash cans"), cfg.trashcans, _("Items from trash cans are added to the list, too.") + note)
		add(_("Recordings"), cfg.recordings, _("If enabled, recordings are added to the list.") + note)
		add(_("Other movie files"), cfg.other_movies, _("If enabled, other movie files are added to the list.") + note)
		add(_("Audio files"), cfg.audios, _("If enabled, audio files are added to the list.") + note)
		add(_("DVD images"), cfg.dvds, _("If enabled, DVD image files are added to the list.") + note)
		add(_("Pictures"), cfg.pictures, _("If enabled, pictures are added to the list.") + note)
		add(_("Keep selector position"), cfg.position, _("If enabled, the selector stays on the same file when the plugin is started."))
		add(_("Refresh bookmarks"), cfg.refresh_bookmarks, _("Enable refresh bookmarks before each 'Manage files in active bookmarks'. It will add extra time."))
		add(_("Path for 'csv' file"), cfg.csvtarget, _("Select directory to save 'csv' file."))
		add(_("Decimal separator"), cfg.csv_ds, _("Separator for the decimal numbers of the file sizes in the 'csv' file."))
		add(_("Save extended list"), cfg.csv_extended, _("Save an extended '.csv' file list with more data. It takes more time."))
		if cfg.csv_extended.value:
			add(dx + _("Duration"), cfg.csv_duration, _("Add the duration in hours or minutes to the extended list. Creating the list takes longer."))
			add(dx + _("Size and units"), cfg.units, _("Add the file size in the selected unit to the extended list."))
			add(dx + _("Date"), cfg.csv_date, _("Add date or time to the extended list."))
			add(dx + _("Service name"), cfg.csv_servicename, _("Add the service name to the extended list."))
		if config.usage.movielist_trashcan.value:
			add(_("Use trash can"), cfg.move_to_trash, _("Deleted files will be moved to trash can."))
		add(_("Include files of the movie"), cfg.sidecars, _("Subtitles, pictures and texts with the name of the movie are copied, moved, renamed and deleted together with it."))
		add(_("Move selector to next item"), cfg.move_selector, _("The 'OK' button moves the selector to the next item in the list."))
		add(_("Search file by"), cfg.find_title_text, _("Search files by the text at the beginning of the title or anywhere in the title."))
		add(_("Wrap-around search"), cfg.around, _("Continue the search at the other end of the list."))
		add(_("Target directories"), cfg.bookmarks_text, _("Press 'OK' and set target directories as bookmarks for easier selection of target when copying and moving files."))
		add(_("CSFD plugin version"), cfg.csfdtype, _("Use CSFD or CSFD Lite plugin version."))
		self["config"].setList(self.list)
		self.moveToItem(current)

	def keySelect(self):
		if not self.openLocations():
			Setup.keySelect(self)

	def keyOK(self):  # The name of keySelect() in openHDF.
		if not self.openLocations():
			Setup.keyOK(self)

	def openLocations(self):
		"""True if the current item opens a selection of directories."""
		def targetSelected(directory):
			if directory:
				cfg.csvtarget.value = directory
				self["config"].invalidateCurrent()

		item = self["config"].getCurrent()[1]
		currDir = config.movielist.last_videodir.value
		if item is cfg.selected_dirs_text:  # The box saves the bookmarks itself.
			self.session.open(LocationBox, text=_("Create bookmark for selected directory:"), currDir=currDir, bookmarks=cfg.selected_dirs_list)
		elif item is cfg.bookmarks_text:
			self.session.open(LocationBox, text=_("Create target directories as bookmarks for copy and move:"), currDir=currDir, bookmarks=cfg.bookmarks)
		elif item is cfg.csvtarget:
			self.session.openWithCallback(targetSelected, LocationBox, text=_("Select directory to save 'csv' file:"), currDir=cfg.csvtarget.value, autoAdd=False, editDir=True, inhibitDirs=["/autofs", "/bin", "/boot", "/dev", "/etc", "/lib", "/proc", "/sbin", "/sys", "/usr"])
		else:
			return False
		return True


class MovieManagerEditBookmarks(ListScreen):
	def __init__(self, session):
		ListScreen.__init__(self, session, _("List of bookmarks"))
		bookmarks = savedDirs(config.movielist.videodirs)
		if bookmarks:
			config.movielist.videodirs.locations = [[x, x, True, False] for x in bookmarks]  # also those that are not mounted
		self.list = MySelectionList()
		self.list.setItems([(x, x, index, False) for index, x in enumerate(bookmarks)])
		self["config"] = self.list
		self.sort = 0

		self["OkCancelActions"] = HelpableActionMap(self, "OkCancelActions",
			{
			"cancel": (self.exit, _("Close")),
			"ok": (self.toggleSelection, _("Add or remove item of selection")),
			})
		self["MovieManagerActions"] = HelpableActionMap(self, "MovieManagerActions",
			{
			"red": (self.exit, _("Close")),
			"green": (self.deleteSelected, _("Delete selected")),
			"yellow": (self.editCurrent, _("Edit current bookmark")),
			"blue": (self.toggleAllSelection, _("Invert selection")),
			"info": (self.sortList, _("Sort list")),
			}, -2)
		self["key_red"].setText(_("Cancel"))
		self["key_green"].setText(_("Delete"))
		self["key_yellow"].setText(_("Edit"))
		self["key_blue"].setText(_("Inversion"))
		self["description"].setText(_("Use 'OK' to select multiple items. List can be sorted with 'Info/Epg'."))
		self["config"].onSelectionChanged.append(self.bookmark)

	def selectedItems(self):
		current = self["config"].getCurrent()
		return self.list.getSelectionsList() or ([current[0][:3]] if current else [])

	def toggleSelection(self):
		self.list.toggleSelection()
		self.bookmark()

	def toggleAllSelection(self):
		self.list.toggleAllSelection()
		self.bookmark()

	def bookmark(self):
		item = self["config"].getCurrent()
		self["description"].setText(NAME(item) if item else "")
		self["key_yellow"].setText(_("Edit") if len(self.selectedItems()) == 1 else "")

	def sortList(self):
		# A - z, z - a and, with a selection, selected top.
		self.sort = (self.sort + 1) % (3 if self.list.getSelectionsList() else 2)
		if self.sort == 2:
			self.list.sortItems(lambda x: x[3], True)
		else:
			self.list.sortItems(lambda x: alphabeticSortKey(x[0]), self.sort == 1)
		self["description"].setText((_("Sorted from A to Z."), _("Sorted from Z to A."), _("Selected top."))[self.sort])

	def deleteSelected(self):
		selected = len(self.selectedItems())
		if selected:
			msg = ngettext("Are you sure you want to delete %s selected bookmark?", "Are you sure you want to delete %s selected bookmarks?", selected) % selected
			self.session.openWithCallback(self.delete, MessageBox, msg, type=MessageBox.TYPE_YESNO, default=False)

	def delete(self, choice):
		if choice:
			items = self.selectedItems()
			names = {x[0] for x in items}
			self.list.removeItems({x[2] for x in items})
			self.saveBookmarks([x for x in config.movielist.videodirs.value if x not in names])
			self.bookmark()

	def saveBookmarks(self, bookmarks):
		config.movielist.videodirs.value = bookmarks
		config.movielist.videodirs.save()

	def editCurrent(self):
		items = self.selectedItems()
		if len(items) == 1:
			self.session.openWithCallback(boundFunction(self.changeBookmark, items[0]), VirtualKeyBoard, title=_("Edit bookmark"), text=items[0][0])

	def changeBookmark(self, item, name):
		if not name:
			return
		name = os.path.join(name, "")
		bookmarks = config.movielist.videodirs.value
		if name == item[0] or item[0] not in bookmarks:
			return
		if name in bookmarks or not os.path.isdir(name):  # enigma2 does not save a directory that does not exist.
			text = _("The path %s already exists.") if name in bookmarks else _("The directory '%s' does not exist.")
			self.session.open(MessageBox, text % name, type=MessageBox.TYPE_ERROR, timeout=5)
			return
		self.list.changeItem(item[2], name, name)
		self.saveBookmarks([name if x == item[0] else x for x in bookmarks])

	def exit(self):
		config.movielist.videodirs.load()
		self.close()


class MovieManagerFileInfo(Screen):
	skin = """
	<screen name="MovieManagerFileInfo" position="center,center" size="980,220" resolution="1280,720" title="Info">
		<widget name="name" position="10,10" size="e-20,64" font="Regular;24" valign="center"/>
		<widget name="path" position="10,80" size="e-20,50" font="Regular;18" valign="center"/>
		<eLabel position="10,137" size="e-20,1" backgroundColor="#00999999"/>
		<widget source="service" render="Label" position="10,145" size="470,30" font="Regular;20" valign="center">
			<convert type="ServiceTime">StartTime</convert>
			<convert type="ClockToText">Format:%a %d.%m.%Y, %H:%M</convert>
		</widget>
		<widget source="service" render="Label" position="490,145" size="e-500,30" font="Regular;20" halign="right" valign="center" noWrap="1">
			<convert type="MovieInfo">RecordServiceName</convert>
		</widget>
		<widget name="size" position="10,180" size="300,30" font="Regular;20" valign="center"/>
		<widget source="service" render="Label" position="340,180" size="300,30" font="Regular;20" halign="center" valign="center">
			<convert type="ServiceTime">Duration</convert>
			<convert type="ClockToText">AsLengthSeconds</convert>
		</widget>
		<widget name="play" position="670,180" size="300,30" font="Regular;20" halign="right" valign="center"/>
	</screen>"""

	def __init__(self, session, item, last_position, filesize):
		Screen.__init__(self, session)
		self.setTitle(_("Current item info"))
		self["name"] = Label(NAME(item))
		self["path"] = Label(ITEM(item).getPath())
		self["size"] = Label(filesize)
		self["play"] = Label(last_position)
		self["service"] = ServiceEvent()
		self["service"].newService(ITEM(item))
		keys = ("ok", "cancel", "green", "red", "info", "keyChannelUp", "keyChannelDown", "keyLeft", "keyRight", "keyUp", "keyDown")
		self["actions"] = ActionMap(["MovieManagerActions", "OkCancelActions", "InfobarChannelSelection"], dict.fromkeys(keys, self.close), -2)


class MovieManagerNonModalMessageBoxDialog(Screen):
	skin = """
	<screen name="NonModalMessageBoxDialog" position="center,center" size="470,120" resolution="1280,720" backgroundColor="#00606060" zPosition="10" flags="wfNoBorder">
		<widget name="message" position="center,center" size="466,116" font="Regular;20" valign="center" halign="center"/>
	</screen>"""

	def __init__(self, session, text, seconds=1):
		Screen.__init__(self, session)
		self["message"] = Label(text)
		self.timer = eTimer()
		self.timer.callback.append(self.timeout)
		self.timer.start(seconds * 1000, True)

	def timeout(self):
		self.session.deleteDialog(self)
