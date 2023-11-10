"""Application Module defines application generation methods."""
import hashlib
import os
import re
import shutil
import subprocess  # nosec
import sys
import tarfile
import yaml

from urllib import request

from app_gen_tool.common import to_camel_case
from app_gen_tool import constants


class Application(object):
    """Define Application Object.

    TODO: Future work. Split into base class, and the child class for armada and fluxcd,
    respectively.
    """

    def __init__(self, app_data: dict, app_type: str, output_folder: str):
        # Initialize application config
        self._app: dict = {}
        self._app_type = app_type
        self._app = app_data['appManifestFile-config']
        self._temp_app_dir = os.path.join(constants.TEMP_USER_DIR, self.get_app_name())
        self.output_folder: str = os.path.join(output_folder, self.get_app_name())

        self.APP_NAME = self._app['appName']
        self.APP_NAME_WITH_UNDERSCORE = self._app['appName'].replace('-', '_')
        self.APP_NAME_CAMEL_CASE = self._app['appName'].replace('-', ' ').title().replace(' ', '')

        # Initialize chartgroup
        self._chartgroup = app_data['appManifestFile-config']['chartGroup']
        for i in range(len(self._chartgroup)):
            self._chartgroup[i]['namespace'] = self._app['namespace']

        # Create empty list that will contain all the charts
        self._listcharts = {}
        self._listcharts['chart_names'] = []
        self._listcharts['namespace'] = self._app['namespace']

        # Initialize chart
        self._chart = app_data['appManifestFile-config']['chart']
        for i in range(len(self._chart)):
            self._chart[i]['namespace'] = self._app['namespace']
            self._listcharts['chart_names'].append(self._chart[i]['name'])
            if self._app_type == "armada":
                self._chart[i]['releasePrefix'] = self._app['manifest']['releasePrefix']

        # Initialize Armada manifest
        if self._app_type == "armada":
            self._manifest = app_data['appManifestFile-config']['manifest']
            self._manifest['chart_groups'] = []
            for i in range(len(self._chartgroup)):
                self._manifest['chart_groups'].append(self._chartgroup[i]['name'])

        # Initialize setup data
        self.plugin_setup = app_data['setupFile-config']

        # Initialize metadata
        self.metadata = app_data['metadataFile-config']

    # TODO: Validate values
    def _validate_app_values(self, app_data):  # pylint: disable=unused-argument
        return True

    # TODO: Validate values
    def _validate_manifest_values(self, manifest_data):  # pylint: disable=unused-argument
        return True

    # TODO: Validate values
    def _validate_chartgroup_values(self, chartgroup_data):  # pylint: disable=unused-argument
        return True

    # TODO: Validate values
    def _validate_chart_values(self, chart_data):  # pylint: disable=unused-argument
        return True

    def _validate_app_attributes(self):
        if not self._validate_app_values(self._app):
            return False
        if not self._validate_manifest_values(self._manifest):
            return False
        if not self._validate_chartgroup_values(self._chartgroup):
            return False
        if not self._validate_chart_values(self._chart):
            return False

        return True

    def check_charts(self):
        """Subprocess that checks chart information."""
        charts = self._chart
        for chart in charts:

            manifest_data: dict = {}
            chart_file_data: dict = {}
            chart_yaml_file = os.path.join(chart['path'], "Chart.yaml")

            manifest_data['name'], manifest_data['version'] = chart['name'], chart['version']

            if chart['_pathType'] == 'dir':
                try:
                    chart_metadata_f = \
                        open(
                            chart_yaml_file,
                            'r',
                            encoding='utf-8'
                        )
                except Exception as e:
                    print(f'ERROR: {e}')
                    sys.exit(1)
                chart_file_lines = chart_metadata_f.readlines()
                chart_file_lines = \
                    [cline for cline in chart_file_lines if len(cline) > 0 and cline[0] != '#']
                chart_metadata_f.close()
                for line in chart_file_lines:
                    line = line.rstrip('\n')
                    line_data = line.split()
                    if not line_data:
                        continue
                    if 'name:' in line_data[0]:
                        chart_file_data['name'] = line_data[-1]
                    elif 'version:' in line_data[0]:
                        chart_file_data['version'] = line_data[-1]

            # To-do chart type different from dir
            for key in manifest_data:
                err_str = ''
                if key not in chart_file_data:
                    err_str = \
                        f'"{key}" is present in app-manifest.yaml but not in {chart_yaml_file}'
                    raise KeyError(err_str)
                if manifest_data[key] != chart_file_data[key]:
                    err_str = \
                        f'"{key}" has different values in app-manifest.yaml and {chart_yaml_file}'
                    raise ValueError(err_str)

    def get_app_name(self):
        """Return name of app."""
        return self._app['appName']

    def _print_helm_version(self) -> None:

        print("Getting which version of helm is in use.")

        cmd_lint = ['helm', 'version']
        subproc = subprocess.run(
            cmd_lint,
            env=os.environ.copy(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )

        if subproc.returncode == 0:
            print(str(subproc.stdout, encoding='utf-8'))
        else:
            print(str(subproc.stdout, encoding='utf-8'))
            print(str(subproc.stderr, encoding='utf-8'))
            return False

    def _package_helm_chart(self, chart, chart_dir) -> bool:
        """Sub-process of app generation. Generate application helm-charts tarball."""
        # lint helm chart
        print(f"Linting Helm Chart: {chart['path']}")
        print(f"Chart Directory: {chart_dir}")

        cmd_lint = ['helm', 'lint', chart['path']]
        subproc = subprocess.run(
            cmd_lint,
            env=os.environ.copy(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )

        if subproc.returncode == 0:
            print(str(subproc.stdout, encoding='utf-8'))
        else:
            print(str(subproc.stdout, encoding='utf-8'))
            print(str(subproc.stderr, encoding='utf-8'))
            return False

        # package helm chart
        cmd_package = ['helm', 'package', chart['path'], '--destination=' + chart_dir]
        subproc = subprocess.run(
            cmd_package,
            env=os.environ.copy(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )

        if subproc.returncode == 0:
            output = str(subproc.stdout, encoding='utf-8')
            print(output)
            # capture tarball name
            for words in output.split('/'):
                if 'tgz' in words:
                    chart['tarballName'] = words.rstrip('\n')
        else:
            print(subproc.stderr)
            return False

        return True

    # pyyaml does not support writing yaml block with initial indent
    # add initial indent for yaml block substitution
    def _write_yaml_to_manifest(self, key, src, init_indent):

        target = {}
        # add heading key
        target[key] = src
        lines = yaml.safe_dump(target).split('\n')
        # remove ending space and first line
        lines.pop()
        lines.pop(0)
        indents = ' ' * init_indent
        for i in range(len(lines)):
            lines[i] = indents + lines[i]
        # restore ending '\n'
        return '\n'.join(lines) + '\n'

    def _substitute_values(self, in_line, dicts):

        out_line = in_line
        pattern = re.compile(r'\$.+?\$')
        results = pattern.findall(out_line)
        if results:
            for result in results:
                result_word = result.strip('$').split('%')
                value_key = result_word[0]
                value_default = ''
                if len(result_word) > 1:
                    value_default = result_word[1]
                # underscore case to camel case
                value = to_camel_case(value_key)
                if value in dicts:
                    out_line = out_line.replace(result, str(dicts[value]))
                elif value_default:
                    out_line = out_line.replace(result, value_default)

        if out_line == in_line:
            return out_line, False
        else:
            return out_line, True

    def _substitute_blocks(self, in_line, dicts):
        out_line = in_line
        result = re.search(r'@\S+\|\d+@', out_line)
        if result:
            block_key = result.group().strip('@').split('|')
            key = block_key[0].lower()
            indent = int(block_key[1])
            if key in dicts:
                out_line = self._write_yaml_to_manifest(key, dicts[key], indent)
            else:
                out_line = ''

        return out_line

    # Fetch info from helm chart to fill
    # the values that needs to be substituted
    # Below info are needed:
    # - waitLabelKey
    # - chartArcname
    def _fetch_info_from_chart(self, chart_idx):

        a_chart = self._chart[chart_idx]
        bin_fetch_script = os.path.join(constants.APP_GEN_PY_PATH, constants.BIN_FETCH_CHART_INFO)
        # waitLabelKey
        # search for the key of label which indicates '.Release.Name'
        # within deployment, statefulset, daemonset yaml file
        cmd = [bin_fetch_script, 'waitlabel', a_chart['path']]
        subproc = subprocess.run(
            cmd,
            env=os.environ.copy(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )

        if subproc.returncode == 0:
            output = str(subproc.stdout, encoding='utf-8')
            if output.strip():
                a_chart['waitLabelKey'] = output.strip()

        if 'waitLabelKey' not in a_chart:
            print(f"The label which indicates .Release.Name is not found in {a_chart['name']}.")
            return False

        # chartArcname is the helm chart name in Chart.yaml
        # it is used as tarball arcname during helm package
        cmd = [bin_fetch_script, 'chartname', a_chart['path']]
        subproc = subprocess.run(
            cmd,
            env=os.environ.copy(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )

        if subproc.returncode == 0:
            output = str(subproc.stdout, encoding='utf-8')
            if output.strip():
                a_chart['chartArcname'] = output.strip()

        if 'chartArcname' not in a_chart:
            print(f"The name within Chart.yaml of chart {a_chart['name']} folder is not found")
            return False

        return True

    # TODO: sub-chart dependency check
    def _gen_helm_chart_tarball(self, chart, chart_dir):
        """Sub-process of app generation. lint and package helm chart"""
        ret = False
        chart_path = ''
        print(f'Processing chart {chart["name"]}...')
        # check pathtype of the chart
        if chart['_pathType'] == 'git':
            # download git

            print("Processing chart _pathType git...")

            if not os.path.exists(self._temp_app_dir):
                os.makedirs(self._temp_app_dir)
            # if the git folder exists, check git name and use that folder
            # otherwise git clone from upstream
            if not os.path.exists(self._temp_app_dir + chart['_gitname']):
                saved_pwd = os.getcwd()
                os.chdir(self._temp_app_dir)
                cmd = ['git', 'clone', chart['path']]

                subproc = subprocess.run(
                    cmd,
                    env=os.environ.copy(),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )

                if subproc.returncode != 0:
                    output = str(subproc.stderr, encoding='utf-8')
                    print(output)
                    print(f'Error: git clone {chart["_gitname"]} failed')
                    os.chdir(saved_pwd)
                    return False
                os.chdir(saved_pwd)
            else:
                # git pull to ensure folder up-to-date
                saved_pwd = os.getcwd()
                os.chdir(self._temp_app_dir + chart['_gitname'])
                cmd = ['git', 'pull']

                subproc = subprocess.run(
                    cmd,
                    env=os.environ.copy(),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )

                if subproc.returncode != 0:
                    output = str(subproc.stderr, encoding='utf-8')
                    print(output)
                    print(f'Error: git pull for {chart["_gitname"]} failed')
                    os.chdir(saved_pwd)
                    return False

                os.chdir(saved_pwd)

            chart_path = os.path.join(self._temp_app_dir, chart['_gitname'], chart['subpath'])

        elif chart['_pathType'] == 'tarball':

            print("Processing chart _pathType tarball...")

            if not os.path.exists(self._temp_app_dir):
                os.makedirs(self._temp_app_dir)
            try:
                # check whether it's a url or local tarball
                if not os.path.exists(chart['path']):
                    # download tarball
                    tarpath = self._temp_app_dir + chart['_tarname'] + '.tgz'
                    if not os.path.exists(tarpath):
                        res = request.urlopen(chart['path'])  # nosec
                        with open(tarpath, 'wb') as f:
                            f.write(res.read())
                else:
                    tarpath = chart['path']

                # extract tarball
                chart_tar = tarfile.open(tarpath, 'r:gz')
                chart_files = chart_tar.getnames()

                # get tar arcname for packaging helm chart process
                # TODO: compatible with the case that there is no arcname
                chart['_tarArcname'] = chart_files[0].split('/')[0]
                if not os.path.exists(chart['_tarArcname']):
                    for chart_file in chart_files:
                        chart_tar.extract(chart_file, self._temp_app_dir)
                chart_tar.close()
            except Exception as e:
                print(f'Error: {e}')
                return False

            chart_path = os.path.join(self._temp_app_dir, chart['_tarArcname'], chart['subpath'])

        elif chart['_pathType'] == 'dir':

            print("Processing chart _pathType dir...")

            chart_path = chart['path']

        # update chart path
        # remove ending '/', if it exists...
        chart['path'] = chart_path.rstrip('/')
        # lint and package
        ret = self._package_helm_chart(chart, chart_dir)

        return ret

    def _gen_armada_manifest(self):
        """Sub-process of app generation. Generate application manifest file."""
        # check manifest file existance
        app_yaml_file = f"{self._app['appName']}.yaml"
        manifest_file = os.path.join(self._app['outputArmadaDir'], app_yaml_file)
        if os.path.exists(manifest_file):
            os.remove(manifest_file)

        # update schema path to abspath
        chart_template = os.path.join(constants.APP_GEN_PY_PATH, constants.ARMADA_CHART_TEMPLATE)
        chartgroup_template = \
            os.path.join(constants.APP_GEN_PY_PATH, constants.ARMADA_CHARTGROUP_TEMPLATE)
        manifest_template = \
            os.path.join(constants.APP_GEN_PY_PATH, constants.ARMADA_MANIFEST_TEMPLATE)

        # generate chart schema
        try:
            with open(chart_template, 'r', encoding='utf-8') as f:
                chart_schema = f.readlines()
        except FileNotFoundError:
            print(f'File {chart_template} not found')
            return False

        with open(manifest_file, 'a', encoding='utf-8') as f:
            # iterate each armada_chart
            for idx in range(len(self._chart)):
                a_chart = self._chart[idx]
                # fetch chart specific info
                if not self._fetch_info_from_chart(idx):
                    return False
                for line in chart_schema:
                    # substitute template values to chart values
                    out_line, substituted = self._substitute_values(line, a_chart)
                    if not substituted:
                        # substitute template blocks to chart blocks
                        out_line = self._substitute_blocks(line, a_chart)
                    f.write(out_line)

        # generate chartgroup schema
        try:
            with open(chartgroup_template, 'r', encoding='utf-8') as f:
                chartgroup_schema = f.readlines()
        except FileNotFoundError:
            print(f'File {chartgroup_template} not found')
            return False

        with open(manifest_file, 'a', encoding='utf-8') as f:
            # iterate each chartgroup
            for chartgroup in self._chartgroup:
                for line in chartgroup_schema:
                    # substitute template values to chartgroup values
                    out_line, substituted = self._substitute_values(line, chartgroup)
                    if not substituted:
                        # substitute template blocks to chartgroup blocks
                        out_line = self._substitute_blocks(line, chartgroup)
                    f.write(out_line)

        # generate manifest schema
        try:
            with open(manifest_template, 'r', encoding="utf-8") as f:
                manifest_schema = f.readlines()
        except FileNotFoundError:
            print(f'File {manifest_template} not found')
            return False
        with open(manifest_file, 'a', encoding="utf-8") as f:
            # only one manifest in an application
            manifest = self._manifest
            # substitute values
            for line in manifest_schema:
                # substitute template values to manifest values
                out_line, substituted = self._substitute_values(line, manifest)
                if not substituted:
                    # substitute template blocks to manifest blocks
                    out_line = self._substitute_blocks(line, manifest)
                f.write(out_line)

        return True

    def _gen_fluxcd_manifest(self):  # pylint: disable=too-many-return-statements
        """Sub-process of app generation. Generate application fluxcd manifest files."""
        # check manifest file existance
        fluxcd_dir = self._app['outputManifestDir']

        # update schema path to abspath
        kustomization_template = \
            os.path.join(constants.APP_GEN_PY_PATH, constants.FLUXCD_KUSTOMIZATION_TEMPLATE)

        base_helmrepo_template = \
            os.path.join(
                constants.APP_GEN_PY_PATH,
                constants.FLUXCD_BASE_TEMPLATES,
                'helmrepository.template'
            )

        base_kustom_template = \
            os.path.join(
                constants.APP_GEN_PY_PATH,
                constants.FLUXCD_BASE_TEMPLATES,
                'kustomization.template'
            )

        base_namespace_template = \
            os.path.join(
                constants.APP_GEN_PY_PATH,
                constants.FLUXCD_BASE_TEMPLATES,
                'namespace.template'
            )

        manifest_helmrelease_template = \
            os.path.join(
                constants.APP_GEN_PY_PATH,
                constants.FLUXCD_MANIFEST_TEMPLATE,
                'helmrelease.template'
            )

        manifest_kustomization_template = \
            os.path.join(
                constants.APP_GEN_PY_PATH,
                constants.FLUXCD_MANIFEST_TEMPLATE,
                'kustomization.template'
            )

        manifest = self._app
        chartgroup = self._listcharts
        chart = self._chart

        # generate kustomization file
        try:
            with open(kustomization_template, 'r', encoding="utf-8") as f:
                kustomization_schema = f.readlines()
        except FileNotFoundError:
            print(f'File {kustomization_template} not found')
            return False
        kustom_file = fluxcd_dir + 'kustomization.yaml'
        with open(kustom_file, 'a', encoding="utf-8") as f:
            # substitute values
            for line in kustomization_schema:
                # substitute template values to manifest values
                out_line, substituted = self._substitute_values(line, chartgroup)
                if not substituted:
                    # substitute template blocks to manifest blocks
                    out_line = self._substitute_blocks(line, chartgroup)
                f.write(out_line)

        # generate base/namespace file
        try:
            with open(base_namespace_template, 'r', encoding="utf-8") as f:
                base_namespace_schema = f.readlines()
        except FileNotFoundError:
            print(f'File {base_namespace_template} not found')
            return False
        base_namespace_file = os.path.join(fluxcd_dir, 'base', 'namespace.yaml')
        with open(base_namespace_file, 'a', encoding="utf-8") as f:
            # substitute values
            for line in base_namespace_schema:
                # substitute template values to manifest values
                out_line, substituted = self._substitute_values(line, manifest)
                if not substituted:
                    # substitute template blocks to manifest blocks
                    out_line = self._substitute_blocks(line, manifest)
                f.write(out_line)

        # generate base/kustomization file
        # generate base/helmrepository file
        # Both yaml files don't need to add informations from the input file
        try:
            with open(base_kustom_template, 'r', encoding="utf-8") as f:
                base_kustom_schema = f.readlines()
        except FileNotFoundError:
            print(f'File {base_kustom_template} not found')
            return False

        base_kustom_file = os.path.join(fluxcd_dir, 'base', 'kustomization.yaml')
        with open(base_kustom_file, 'a', encoding="utf-8") as f:
            for line in base_kustom_schema:
                out_line = line
                f.write(out_line)

        try:
            with open(base_helmrepo_template, 'r', encoding="utf-8") as f:
                base_helmrepo_schema = f.readlines()
        except FileNotFoundError:
            print(f'File {base_helmrepo_template} not found')
            return False

        base_helmrepo_file = os.path.join(fluxcd_dir, 'base', 'helmrepository.yaml')
        with open(base_helmrepo_file, 'a', encoding="utf-8") as f:
            for line in base_helmrepo_schema:
                out_line = line
                f.write(out_line)

        # iterate each fluxcd_chart for the generation of its fluxcd manifests
        for idx in range(len(chart)):
            a_chart = chart[idx]

            # generate manifest/helmrelease file
            try:
                with open(manifest_helmrelease_template, 'r', encoding="utf-8") as f:
                    manifest_helmrelease_schema = f.readlines()
            except FileNotFoundError:
                print(f'File {manifest_helmrelease_template} not found')
                return False

            manifest_helmrelease_file = \
                os.path.join(fluxcd_dir, a_chart['name'], 'helmrelease.yaml')

            with open(manifest_helmrelease_file, 'a', encoding="utf-8") as f:
                # fetch chart specific info
                for line in manifest_helmrelease_schema:
                    # substitute template values to chart values
                    out_line, substituted = self._substitute_values(line, a_chart)
                    if not substituted:
                        # substitute template blocks to chart blocks
                        out_line = self._substitute_blocks(line, a_chart)
                    f.write(out_line)

            # generate manifest/kustomizaion file
            try:
                with open(manifest_kustomization_template, 'r', encoding="utf-8") as f:
                    manifest_kustomization_schema = f.readlines()
            except FileNotFoundError:
                print(f'File {manifest_kustomization_template} not found')
                return False

            manifest_kustomization_file = \
                os.path.join(fluxcd_dir, a_chart['name'], 'kustomization.yaml')

            with open(manifest_kustomization_file, 'a', encoding="utf-8") as f:
                # fetch chart specific info
                for line in manifest_kustomization_schema:
                    # substitute template values to chart values
                    out_line, substituted = self._substitute_values(line, a_chart)
                    if not substituted:
                        # substitute template blocks to chart blocks
                        out_line = self._substitute_blocks(line, a_chart)
                    f.write(out_line)

            # file names
            system_overrides_name = f"{a_chart['name']}-system-overrides.yaml"
            static_overrides_name = f"{a_chart['name']}-static-overrides.yaml"

            # generate an empty manifest/system-overrides file
            system_override_file = os.path.join(fluxcd_dir, a_chart['name'], system_overrides_name)
            open(system_override_file, 'w', encoding="utf-8").close()

            # generate a manifest/static-overrides file
            static_override_file = os.path.join(fluxcd_dir, a_chart['name'], static_overrides_name)
            open(static_override_file, 'w', encoding="utf-8").close()

        return True

    # Sub-process of app generation
    # generate application plugin files
    def _gen_plugins(self):

        plugin_dir = self._app['outputPluginDir']

        common_template = os.path.join(constants.APP_GEN_PY_PATH, constants.FLUXCD_COMMON_TEMPLATE)
        helm_template = os.path.join(constants.APP_GEN_PY_PATH, constants.FLUXCD_HELM_TEMPLATE)
        kustomize_template = \
            os.path.join(constants.APP_GEN_PY_PATH, constants.FLUXCD_KUSTOMIZE_TEMPLATE)
        lifecycle_template = \
            os.path.join(constants.APP_GEN_PY_PATH, constants.FLUXCD_LIFECYCLE_TEMPLATE)

        appname = 'k8sapp_' + self.APP_NAME_WITH_UNDERSCORE
        namespace = self._app['namespace']
        chart = self._chart
        name = self._chart[0]['name']

        # generate Common files
        try:
            with open(common_template, 'r', encoding="utf-8") as f:
                common_schema = f.read()
        except FileNotFoundError:
            print(f'File {common_template} not found')
            return False

        common_file = os.path.join(plugin_dir, appname, 'common', 'constants.py')
        output = common_schema.format(appname=appname, name=name, namespace=namespace)

        with open(common_file, "w", encoding="utf-8") as f:
            f.write(output)

        self.create_init_file(self._app['outputCommonDir'])

        # Generate Helm files
        try:
            with open(helm_template, 'r', encoding="utf-8") as f:
                helm_schema = f.read()
        except FileNotFoundError:
            print(f'File {helm_template} not found')
            return False

        for idx in range(len(chart)):
            a_chart = chart[idx]

            updated_chart_name = a_chart['name'].replace(" ", "_").replace("-", "_") + '.py'
            helm_file = os.path.join(plugin_dir, appname, 'helm', updated_chart_name)

            name = a_chart['name'].replace('-', ' ').title().replace(' ', '')
            namespace = a_chart['namespace']

            output = helm_schema.format(appname=appname, name=name)

            with open(helm_file, "w", encoding="utf-8") as f:
                f.write(output)

        self.create_init_file(self._app['outputHelmDir'])

        # Generate Kustomize files
        try:
            with open(kustomize_template, 'r', encoding="utf-8") as f:
                kustomize_schema = f.read()
        except FileNotFoundError:
            print(f'File {kustomize_template} not found')
            return False

        kustomize_file_name = f"kustomie_{self.APP_NAME_WITH_UNDERSCORE}.py"
        kustomize_file = os.path.join(plugin_dir, appname, 'kustomize', kustomize_file_name)
        output = kustomize_schema.format(appname=appname, appnameStriped=self.APP_NAME_CAMEL_CASE)

        with open(kustomize_file, "w", encoding="utf-8") as f:
            f.write(output)

        self.create_init_file(self._app['outputKustomizeDir'])

        # Generate Lifecycle files
        try:
            with open(lifecycle_template, 'r', encoding="utf-8") as f:
                lifecycle_schema = f.read()
        except FileNotFoundError:
            print(f'File {lifecycle_template} not found')
            return False

        lifecycle_file_name = f"lifecycle_{self.APP_NAME_WITH_UNDERSCORE}.py"
        lifecycle_file = os.path.join(plugin_dir, appname, 'lifecycle', lifecycle_file_name)
        output = lifecycle_schema.format(appnameStriped=self.APP_NAME_CAMEL_CASE)

        with open(lifecycle_file, "w", encoding="utf-8") as f:
            f.write(output)

        self.create_init_file(self._app['outputLifecycleDir'])

        # Generate setup.py
        setup_py_file = plugin_dir + '/setup.py'
        setup_py_file = os.path.join(plugin_dir, 'setup.py')
        file_content = \
            '"""import setuptools\n\nsetuptools.setup(\n    ' \
            'setup_requires=["pbr>=2.0.0"],\n    pbr=True)"""'

        with open(setup_py_file, 'w', encoding="utf-8") as f:
            f.write(file_content)
            f.close()

        # Generate setup.cfg file
        self.write_app_setup()

        self.create_init_file(plugin_dir)

        directory = os.path.join(plugin_dir, appname)
        self.create_init_file(directory)

        return True

    def create_init_file(self, app_path: str):
        """Subprocess that creates __init__.py file."""
        init_file = os.path.join(app_path, "__init__.py")
        open(init_file, 'w', encoding="utf-8").close()

    def write_app_setup(self):
        """Subprocess that writes the setup.cfg file."""
        def split_and_format_value(value) -> str:
            if isinstance(value, str):
                return ''.join([f'\t{lin}\n' for lin in value.split('\n')])
            else:
                return ''.join([f'\t{lin}\n' for lin in value])

        def expected_order(tup: tuple) -> int:
            if tup[0] == 'name':
                return 0
            elif tup[0] == 'summary':
                return 1
            return 2

        yml_data = self.plugin_setup
        yml_data['metadata']['name'] = f'k8sapp-{self.APP_NAME}'
        yml_data['metadata']['summary'] = f'StarlingX sysinv extensions for {self.APP_NAME}'
        yml_data['metadata'] = dict(sorted(yml_data['metadata'].items(), key=expected_order))

        out = ''
        for label in yml_data:
            out += f'[{label}]\n'
            for key, val in yml_data[label].items():
                if label == 'metadata' and val is None:
                    raise ValueError(f'You should\'ve written a value for: {key}')
                elif isinstance(val, list):
                    out += f'{key} = {val}\n'
                else:
                    out += f'{key} =\n'
                    out += split_and_format_value(val)
            out += '\n'
        charts_data = self._chart
        plugins_names = []
        for dic in charts_data:
            plugins_names.append(dic['name'])
        out += f'[files]\npackages =\n\tk8sapp_{self.APP_NAME_WITH_UNDERSCORE}\n\n'
        out += '[global]\nsetup-hooks =\n\tpbr.hooks.setup_hook\n\n'
        out += '[entry_points]\nsystemconfig.helm_applications =\n\t' \
               f'{self.APP_NAME} = systemconfig.helm_plugins.{self.APP_NAME_WITH_UNDERSCORE}\n\n' \
               f'systemconfig.helm_plugins.{self.APP_NAME_WITH_UNDERSCORE} =\n'

        for i, plug in enumerate(plugins_names):

            out += \
                f'\t{i+1:03d}_{plug} = k8sapp_{self.APP_NAME_WITH_UNDERSCORE}.' \
                f'helm.{plug.replace("-","_")}'

            out += f':{plug.replace("-", " ").title().replace(" ", "")}Helm\n'

        out += '\n'
        out += \
            'systemconfig.fluxcd.kustomize_ops =\n' \
            f'\t{self.APP_NAME} = k8sapp_{self.APP_NAME_WITH_UNDERSCORE}.kustomize.kustomize_' \
            f'{self.APP_NAME_WITH_UNDERSCORE}:{self.APP_NAME_CAMEL_CASE}' \
            'FluxCDKustomizeOperator\n\n' \
            'systemconfig.app_lifecycle =\n' \
            f'\t{self.APP_NAME} = k8sapp_{self.APP_NAME_WITH_UNDERSCORE}.lifecycle.lifecycle_' \
            f'{self.APP_NAME_WITH_UNDERSCORE}:{self.APP_NAME_CAMEL_CASE}AppLifecycleOperator\n\n'
        out += '[bdist_wheel]\nuniversal = 1'
        with open(f'{self._app["outputPluginDir"]}/setup.cfg', 'w+', encoding="utf-8") as f:
            f.write(out)

    # Sub-process of app generation
    # generate application metadata
    def _gen_metadata(self, package_type, output_directory):
        """Get the keys and values defined in the input yaml and writes the metadata.yaml app file.

        """

        yml_data = self.metadata
        app_name, app_version = self._app['appName'], self._app['appVersion']
        metadata_file = os.path.join(output_directory, 'metadata.yaml')

        try:
            with open(metadata_file, 'w', encoding="utf-8") as f:
                f.write(f'app_name: {app_name}\napp_version: {app_version}')

            if package_type == 'fluxcd':
                with open(metadata_file, 'a', encoding="utf-8") as f:
                    f.write('\nhelm_repo: stx-platform\n')
                    if yml_data is not None:
                        yaml.safe_dump(yml_data, f)
        except Exception:
            return False

        return True

    # Sub-process of app generation
    # generate application sha256 file
    def _gen_sha256(self, in_file):
        with open(in_file, 'rb') as f:
            out_sha256 = hashlib.sha256(f.read()).hexdigest()
        return out_sha256

    # Sub-process of app generation
    # generate plugin wheels
    def _gen_plugin_wheels(self):

        dirplugins = self._app['outputPluginDir']

        store_cwd = os.getcwd()
        os.makedirs(dirplugins, exist_ok=True)
        os.chdir(dirplugins)

        command = [
            "python3",
            "setup.py",
            "bdist_wheel",
            "--universal",
            "-d",
            dirplugins]

        try:
            subprocess.call(command, stderr=subprocess.STDOUT, shell=False)
        except Exception:
            return False

        files_to_remove = [
            os.path.join(dirplugins, 'ChangeLog'),
            os.path.join(dirplugins, "AUTHORS")
        ]

        for remove_file in files_to_remove:
            if os.path.exists(remove_file):
                os.remove(remove_file)

        directories_to_remove = [
            os.path.join(dirplugins, 'build'),
            os.path.join(dirplugins, f"k8sapp_{self.APP_NAME_WITH_UNDERSCORE}.egg-info")
        ]

        for directory in directories_to_remove:
            if os.path.exists(directory):
                shutil.rmtree(directory)

        os.chdir(store_cwd)

        return True

    # Sub-process of app generation
    # generate application checksum file and tarball
    def _gen_checksum_and_app_tarball(self, output):

        store_cwd = os.getcwd()
        app_files = []
        os.chdir(output)

        # gen checksum
        # check checksum file existance
        checksum_file = 'checksum.sha256'
        if os.path.exists(checksum_file):
            os.remove(checksum_file)

        try:
            for parent, _, filenames in os.walk('./'):
                for filename in filenames:
                    if filename[-3:] != '.py' and filename[-4:] != '.cfg':
                        app_files.append(os.path.join(parent, filename))
        except Exception as e:
            print(f'Error: {e}')

        try:
            with open(checksum_file, 'a', encoding="utf-8") as f:
                for target_file in sorted(app_files):
                    f.write(self._gen_sha256(target_file) + ' *' + target_file + '\n')
        except Exception as e:
            print(f'Error: {e}')

        app_files.append('./' + checksum_file)

        # gen application tarball
        tarname = f"{self._app['appName']}-{self._app['appVersion']}.tgz"

        with tarfile.open(tarname, 'w:gz') as t:

            for target_file in app_files:
                t.add(target_file)

            t.close()

        os.chdir(store_cwd)
        return tarname

    def _create_flux_dir(self, output_dir):

        if not os.path.exists(self._app['outputFluxChartDir']):
            os.makedirs(self._app['outputFluxChartDir'])
        if not os.path.exists(self._app['outputManifestDir']):
            os.makedirs(self._app['outputFluxBaseDir'])
            for idx in range(len(self._chart)):
                chart = self._chart[idx]
                self._app['outputFluxManifestDir'] = os.path.join(
                    output_dir,
                    'FluxCD',
                    'fluxcd-manifests',
                    chart['name']
                )
                os.makedirs(self._app['outputFluxManifestDir'])

    def _create_plugins_dir(self):

        if not os.path.exists(self._app['outputPluginDir']):
            os.makedirs(self._app['outputPluginDir'])
        if not os.path.exists(self._app['outputHelmDir']):
            os.makedirs(self._app['outputHelmDir'])
        if not os.path.exists(self._app['outputCommonDir']):
            os.makedirs(self._app['outputCommonDir'])
        if not os.path.exists(self._app['outputKustomizeDir']):
            os.makedirs(self._app['outputKustomizeDir'])
        if not os.path.exists(self._app['outputLifecycleDir']):
            os.makedirs(self._app['outputLifecycleDir'])

    def _create_armada_dir(self):

        if not os.path.exists(self._app['outputArmadaDir']):
            os.makedirs(self._app['outputArmadaDir'])
        if not os.path.exists(self._app['outputArmadaChartDir']):
            os.makedirs(self._app['outputArmadaChartDir'])

    def gen_armada_app(self, output_dir, no_package, package_only):
        """Generate armada application, including:

        1. Check chart values
        2. Create Armada directory
        3. Generate helm chart tarballs
        4. Generate armada manifest
        5. Generate metadata file
        6. Generage checksum file
        7. Package Armada application
        """
        ret = False
        if not self._validate_app_attributes():
            print('Error: Some of the app attributes are not valid!')
            return ret

        self._app['outputDir'] = output_dir
        self._app['outputArmadaDir'] = os.path.join(output_dir, 'Armada')
        self._app['outputArmadaChartDir'] = os.path.join(output_dir, 'Armada', 'charts')

        # 1 - Validate input file and helm chart data
        self.check_charts()

        if not package_only:
            # 2. Generate armada directories
            self._create_armada_dir()

            # 3. Generating helm chart tarball
            for chart in self._chart:
                ret = self._gen_helm_chart_tarball(chart, self._app['outputArmadaChartDir'])
                if ret:
                    print(f'Helm chart {chart["name"]} tarball generated!')
                    print('')
                else:
                    print(f'Generating tarball for helm chart: {chart["name"]} error!')
                    return ret

            # 4. Generating armada manifest
            ret = self._gen_armada_manifest()
            if ret:
                print('Armada manifest generated!')
            else:
                print('Armada manifest generation failed!')
                return ret

            # 5. Generating metadata file
            ret = self._gen_metadata('armada', self._app['outputArmadaDir'])
            if ret:
                print('Metadata generated!')
            else:
                print('Armada Metadata generation failed!')
                return ret

        if not no_package:
            # 6&7. Generating checksum file and tarball
            ret = self._gen_checksum_and_app_tarball(self._app['outputArmadaDir'])
            if ret:
                print('Checksum generated!')
                print(f'Armada App tarball generated at {self._app["outputArmadaDir"]}/{ret}')
                print('')
            else:
                print('Checksum and App tarball generation failed!')
                return ret

            return ret

    def gen_fluxcd_app(self, output_dir, no_package, package_only):
        """Function to call all process fot the creation of the FluxCd app tarball

        1 - Validate input file and helm chart data
        2 - Create application directories
        3 - Generate FluxCD Manifests
        4 - Generate application plugins
        5 - Generate application metadata
        6 - Package helm-charts
        7 - Package plugins in wheel format
        8 - Generate checksum
        9 - Package entire application
        """
        app_name_fixed = self._app['appName'].replace(" ", "_").replace("-", "_")
        updated_app_name = f"k8sapp_{app_name_fixed}"

        self._app['outputDir'] = output_dir
        self._app['outputFluxCDDir'] = os.path.join(output_dir, 'FluxCD')
        self._app['outputFluxChartDir'] = os.path.join(output_dir, 'FluxCD', 'charts')
        self._app['outputManifestDir'] = os.path.join(output_dir, 'FluxCD', 'fluxcd-manifests')
        self._app['outputFluxBaseDir'] = \
            os.path.join(output_dir, 'FluxCD', 'fluxcd-manifests', 'base')

        self._app['outputPluginDir'] = os.path.join(output_dir, 'FluxCD', 'plugins')
        self._app['outputHelmDir'] = \
            os.path.join(output_dir, 'FluxCD', 'plugins', updated_app_name, 'helm')
        self._app['outputCommonDir'] = \
            os.path.join(output_dir, 'FluxCD', 'plugins', updated_app_name, 'common')
        self._app['outputKustomizeDir'] = \
            os.path.join(output_dir, 'FluxCD', 'plugins', updated_app_name, 'kustomize')
        self._app['outputLifecycleDir'] = \
            os.path.join(output_dir, 'FluxCD', 'plugins', updated_app_name, 'lifecycle')

        # 0 - Print out helm version.
        self._print_helm_version()

        # 1 - Validate input file and helm chart data
        self.check_charts()

        if not package_only:

            # 2 - Create application directories
            self._create_flux_dir(output_dir)
            self._create_plugins_dir()

            # 3 - Generate FluxCD Manifests
            ret = self._gen_fluxcd_manifest()
            if ret:
                print('FluxCD manifest generated!')
            else:
                print('FluxCCD manifest generation failed!')
                return ret

            # 4 - Generate application plugins
            ret = self._gen_plugins()
            if ret:
                print('FluxCD Plugins generated!')
            else:
                print('FluxCD Plugins generation failed!')
                return ret

            # 5 - Generate application metadata
            ret = self._gen_metadata('fluxcd', self._app['outputFluxCDDir'])
            if ret:
                print('FluxCD Metadata generated!')
            else:
                print('FluxCD Metadata generation failed!')
                return ret

        if not no_package:

            # 6 - Package helm-charts
            for chart in self._chart:
                ret = self._gen_helm_chart_tarball(chart, self._app['outputFluxChartDir'])
                if ret:
                    print(f'Helm chart {chart["name"]} tarball generated!')
                    print('')
                else:
                    print(f'Generating tarball for helm chart: {chart["name"]} error!')
                    return ret

            # 7 - Package plugins in wheel format
            ret = self._gen_plugin_wheels()
            if ret:
                print('Plugin wheels generated!')
            else:
                print('Plugin wheels generation failed!')
                return ret

            # 8 - Generate checksum &&
            # 9 - Package entire application
            ret = self._gen_checksum_and_app_tarball(self._app['outputFluxCDDir'])
            if ret:
                print('Checksum generated!')
                print(f"FluxCD App tarball generated at {self._app['outputFluxCDDir']}/{ret}")
                print('')
            else:
                print('Checksum and App tarball generation failed!')
                return ret

    # For debug
    def print_app_data(self):
        """Debug Print App Data."""
        print(self._app)
        print(self._manifest)
        print(self._chartgroup)
        print(self._chart)
