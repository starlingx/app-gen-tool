import os
import pathlib
import pkg_resources
import sysconfig

from glob import glob
from setuptools import setup, find_packages

PACKAGE_NAME = 'stx-app-generator'
PACKAGE_DIRECTORY = 'app_gen_tool'
SITE_PACKAGES_DIR = sysconfig.get_paths()["purelib"]

with pathlib.Path('requirements.txt').open() as requirements_txt:
    install_requires = [
        str(requirement)
        for requirement
        in pkg_resources.parse_requirements(requirements_txt)
    ]

def _get_list_of_files(directory):
    final_list = []
    file_list = glob(directory + "/**/*", recursive=True)
    for file in file_list:
        # Want to exclude folders
        if os.path.isfile(file):
            final_list.append(file)
    return final_list

setup(
    name=PACKAGE_NAME,
    version='0.1.0',
    description='Tool to generate StarlingX applications from templates using python.',
    install_requires=install_requires,
    entry_points={
        'console_scripts': [
            f'{PACKAGE_NAME} = {PACKAGE_DIRECTORY}.cmd.generator:main',
        ],
    },
    setup_requires=['pbr>=0.5'],
    pbr=True,
    packages=find_packages(),
    include_package_data=True,
    data_files=[
        (
            f'{SITE_PACKAGES_DIR}/{PACKAGE_DIRECTORY}/templates_fluxcd',
            _get_list_of_files(f'{PACKAGE_DIRECTORY}/templates_fluxcd')
        ),
        (
            f'{SITE_PACKAGES_DIR}/{PACKAGE_DIRECTORY}/templates_plugins',
            _get_list_of_files(f'{PACKAGE_DIRECTORY}/templates_plugins')
        ),
        (
            f'{SITE_PACKAGES_DIR}/{PACKAGE_DIRECTORY}/templates_armada',
            _get_list_of_files(f'{PACKAGE_DIRECTORY}/templates_armada')
        ),
    ]
)
