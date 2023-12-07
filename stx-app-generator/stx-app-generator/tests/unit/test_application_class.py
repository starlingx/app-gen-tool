import os
import shutil
import tarfile

from app_gen_tool.fluxcd import FluxCD
from app_gen_tool.generator import parse_yaml, create_app_directories, check_input_file


def _extract(tar_url, extract_path='.'):
    """Extracts content from a .tar package stored on the web"""
    tar = tarfile.open(tar_url, 'r')
    for item in tar:
        tar.extract(item, extract_path)
        if item.name.find(".tgz") != -1 or item.name.find(".tar") != -1:
            _extract(item.name, "./" + item.name[:item.name.rfind('/')])


class TestFluxCDAppGen:
    """Class to run unit tests on app-gen"""

    def setup_class(cls):

        current_file = os.path.abspath(__file__)
        current_folder = os.path.dirname(current_file)
        resource_folder = os.path.join(current_folder, 'resources')
        input_file = os.path.join(resource_folder, 'app-test.yaml')
        test_helm_chart = os.path.join(resource_folder, 'adminer-0.2.1.tgz')

        cls.OUTPUT_FOLDER = os.path.join(current_folder, "TEST_OUTPUT")
        cls.helm_chart_folder = os.path.join(resource_folder, 'adminer')
        cls.app_data = parse_yaml(input_file)

        try:
            cls.app_data['appManifestFile-config']['chartGroup'] = \
                cls.app_data['appManifestFile-config']['chart'][0]\
                ['chartGroup']
        except IndexError:
            print("Please make sure that there is at least one chart"
                  "correctly specified in the app-gen tool")
            return False

        if not os.path.exists(cls.OUTPUT_FOLDER):
            os.makedirs(cls.OUTPUT_FOLDER, exist_ok=True)

        if not os.path.exists(cls.helm_chart_folder):
            _extract(test_helm_chart, cls.helm_chart_folder)

    def teardown_class(cls):

        if os.path.exists(cls.OUTPUT_FOLDER):
            shutil.rmtree(cls.OUTPUT_FOLDER)

        if os.path.exists(cls.helm_chart_folder):
            shutil.rmtree(cls.helm_chart_folder)

    def test_generate_fluxcd_app(self):

        overwrite = True
        package_only = False
        no_package = False

        if not check_input_file(self.app_data):
            assert False

        app = FluxCD(self.app_data, self.OUTPUT_FOLDER)

        create_app_directories(app.output_folder, overwrite)

        app.generate(package_only, no_package)

        output_file = \
            os.path.join(self.OUTPUT_FOLDER, "FluxCD",
                         'app-adminer-1.0-1.tgz')

        file_exists = os.path.exists(output_file)

        assert file_exists
