from re import search
from setuptools import setup
import setup_translate

pkg = 'Extensions.MovieManager'
with open('MovieManager/__init__.py', encoding='utf-8') as f:
    version = search(r'__version__ = "([^"]+)"', f.read()).group(1)  # The version is only kept there.

setup(name='enigma2-plugin-extensions-moviemanager',
       version=version,
       description="Copy, move, rename and delete several recordings and media files at once.",
       package_dir={pkg: 'MovieManager'},
       packages=[pkg],
       package_data={pkg: ['images/*.png', 'images/*.svg', '*.xml', 'locale/*/LC_MESSAGES/*.mo']},
       cmdclass=setup_translate.cmdclass,  # for translation
      )
