from Plugins.Plugin import PluginDescriptor

from . import _


def main(session, service, **kwargs):
	from .ui import MovieManager  # Only loaded when the plugin is opened, not at the start of enigma2.
	session.open(MovieManager, service, session.current_dialog)


def openWithoutList(session, **kwargs):  # Shows the last directory of the movie list.
	from .ui import MovieManager
	session.open(MovieManager)


def Plugins(**kwargs):
	return [
		PluginDescriptor(name=_("Movie manager"), description=_("Movie manager"), where=PluginDescriptor.WHERE_MOVIELIST, fnc=main),
		PluginDescriptor(name=_("Movie manager"), description=_("Copy, move, rename and delete several files at once"), where=PluginDescriptor.WHERE_PLUGINMENU, icon="images/plugin.png", fnc=openWithoutList)
	]
