import pathlib
import pkg_resources
from setuptools import setup, find_packages

PACKAGE_NAME = 'stx-app-generator'
PACKAGE_DIRECTORY = 'app_gen_tool'

# Read requirements
with pathlib.Path('requirements.txt').open() as requirements_txt:
    install_requires = [
        str(requirement)
        for requirement
        in pkg_resources.parse_requirements(requirements_txt)
    ]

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
    setup_requires=['pbr>=5.0.0'],
    pbr=True,
    packages=find_packages(),
    include_package_data=True,
    package_data={
        'app_gen_tool': [
            'templates_fluxcd/*.template',
            'templates_plugins/*.template',
        ],
    },
)