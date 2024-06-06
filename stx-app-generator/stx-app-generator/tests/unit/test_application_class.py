"""This testfile tests the Application class"""
import git
import os
import shutil
import fnmatch


from app_gen_tool.common import get_chart_from_git
from app_gen_tool.fluxcd import FluxCD
from app_gen_tool.generator import parse_yaml, create_app_directories, check_input_file


class TestFluxCDAppGen:
    """Class to run unit tests on app-gen"""

    def setup_class(cls):

        cls.current_file = os.path.abspath(__file__)
        cls.current_folder = os.path.dirname(cls.current_file)
        cls.resource_folder = os.path.join(cls.current_folder, 'resources')
        input_file = os.path.join(cls.resource_folder, 'app-test.yaml')

        cls.OUTPUT_FOLDER = os.path.join(cls.current_folder, "TEST_OUTPUT")
        cls.helm_chart_folder = os.path.join(cls.resource_folder, 'adminer')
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



    def teardown_class(cls):

        if os.path.exists(cls.OUTPUT_FOLDER):
            shutil.rmtree(cls.OUTPUT_FOLDER)

        if os.path.exists(cls.helm_chart_folder):
            shutil.rmtree(cls.helm_chart_folder)

    def test_generate_fluxcd_app(self):

        file_list = ["metadata.yaml",
                     "fluxcd-manifests/kustomization.yaml",
                     "fluxcd-manifests/base/helmrepository.yaml",
                     "fluxcd-manifests/base/kustomization.yaml",
                     "fluxcd-manifests/base/namespace.yaml",
                     "fluxcd-manifests/adminer/helmrelease.yaml",
                     "fluxcd-manifests/adminer/kustomization.yaml",
                     "fluxcd-manifests/adminer/adminer-static-overrides.yaml",
                     "fluxcd-manifests/adminer/adminer-system-overrides.yaml",
                     ]
        overwrite = True
        package_only = False

        if not check_input_file(self.app_data):
            assert False

        app = FluxCD(self.app_data, self.OUTPUT_FOLDER)

        create_app_directories(app.output_folder, overwrite)

        app.generate(package_only)

        for file in file_list:
            output_file = os.path.join(self.OUTPUT_FOLDER, file)
            file_exists = os.path.exists(output_file)
            if not file_exists:
                print(f"File not found! Error while trying to find {output_file}")
                assert False

    def test_generate_plugins_app(self):

        file_list = ["setup.cfg",
                     "setup.py",
                     "__init__.py",
                     "k8sapp_app_adminer/common/constants.py",
                     "k8sapp_app_adminer/common/__init__.py",
                     "k8sapp_app_adminer/helm/adminer.py",
                     "k8sapp_app_adminer/helm/__init__.py",
                     "k8sapp_app_adminer/kustomize/kustomize_app_adminer.py",
                     "k8sapp_app_adminer/kustomize/__init__.py",
                     "k8sapp_app_adminer/lifecycle/lifecycle_app_adminer.py",
                     "k8sapp_app_adminer/lifecycle/__init__.py",
                     "k8sapp_app_adminer/__init__.py"
                     ]
        overwrite = True
        package_only = False

        if not check_input_file(self.app_data):
            assert False

        app = FluxCD(self.app_data, self.OUTPUT_FOLDER)

        create_app_directories(app.output_folder, overwrite)

        app.generate(package_only)

        for file in file_list:
            output_file = os.path.join(self.OUTPUT_FOLDER, "plugins", file)
            file_exists = os.path.exists(output_file)
            if not file_exists:
                print(f"File not found! Error while trying to find {output_file}")
                assert False

    def test_package_app(self):

        overwrite = [True, False]
        package_only = [False, True]

        if not check_input_file(self.app_data):
            assert False

        app = FluxCD(self.app_data, self.OUTPUT_FOLDER)

        # Run the generator twice, first to generate the files and
        # a second time to test the packaging. Each time the generator
        # runs, it has different conditions for overwrite and package-only
        # 1º run - overwrite: True; package-only: False
        # 2º run - overwrite: False; package-only: True
        for i in range(2):

            create_app_directories(app.output_folder, overwrite[i])
            app.generate(package_only[i])

        output_file = \
            os.path.join(self.OUTPUT_FOLDER,
                         'app-adminer-1.0-1.tgz')

        file_exists = os.path.exists(output_file)

        assert file_exists

    def test_clone_helm_chart_from_git(self):
        """Test cloning helm chart from a git url"""
        helm_chart_git_url = "https://github.com/cetic/helm-adminer.git"
        tmp_folder = os.path.join(self.current_folder, "tmp-git-test")
        try:
            if not os.path.exists(tmp_folder):
                os.makedirs(tmp_folder, exist_ok=False)
            git.Repo.clone_from(helm_chart_git_url, tmp_folder)
            git_name = "helm-adminer"
            new_path = os.path.join(tmp_folder, git_name)
            get_chart_from_git(new_path, tmp_folder, helm_chart_git_url, git_name)
            assert os.path.exists(new_path)
        except git.exc.GitError:
            print(f"git repository {helm_chart_git_url} does not exist or is not public!")
            assert False
        except Exception as e:
            print(f"Exception error {e} occurred!")
            assert False
        finally:
            if os.path.exists(tmp_folder):
                shutil.rmtree(tmp_folder)
            assert not os.path.exists(tmp_folder)

    def test_wheels_package(self):

        overwrite = True
        package_only = False

        if not check_input_file(self.app_data):
            assert False

        app = FluxCD(self.app_data, self.OUTPUT_FOLDER)

        create_app_directories(app.output_folder, overwrite)

        app.generate(package_only)

        FluxCD._gen_plugin_wheels(app)

        output_dir = os.path.join(self.OUTPUT_FOLDER, "plugins")
        file_exists = False
        for root, dirs, files in os.walk(output_dir):
            for file in files:
                if fnmatch.fnmatch(file, '*.whl'):
                    return True

        assert file_exists