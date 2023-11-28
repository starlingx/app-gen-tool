''' Module for generating Armada package'''
import os
import subprocess

from app_gen_tool.application import Application
from app_gen_tool import constants


class Armada(Application):
    """Class for generating Armada package"""
    def __init__(self, app_data, output_folder):
        super().__init__(app_data, output_folder)
        for i in range(len(self._chart)):
            self._chart[i]['releasePrefix'] = self._app['manifest']['releasePrefix']

        # Initialize Armada manifest
        self._manifest = self._app['manifest']
        self._manifest['chart_groups'] = []
        for i in range(len(self._chartgroup)):
            self._manifest['chart_groups'].append(self._chartgroup[i]['name'])

    # Generate armada application, including:
    # 1. Check chart values
    # 2. Create Armada directory
    # 3. Generate helm chart tarballs
    # 4. Generate armada manifest
    # 5. Generate metadata file
    # 6. Generage checksum file
    # 7. Package Armada application
    #
    def generate(self, package_only, no_package):
        """Function called for generating Armada application"""
        ret = False
        if not self._validate_app_attributes():
            print('Error: Some of the app attributes are not valid!')
            return ret

        self._app['outputDir'] = self.output_folder
        self._app['outputArmadaDir'] = os.path.join(self.output_folder, 'Armada')
        self._app['outputArmadaChartDir'] = os.path.join(
            self.output_folder, 'Armada', 'charts'
        )

        # 1 - Validate input file and helm chart data
        self.check_charts()

        if not package_only:
            # 2. Generate armada directories
            self._create_armada_dir()

            # 3. Generating helm chart tarball
            for chart in self._chart:
                ret = self._gen_helm_chart_tarball(
                    chart, self._app['outputArmadaChartDir']
                )
                if ret:
                    print(f'Helm chart {chart["name"]} tarball generated!')
                    print('')
                else:
                    print(
                        f'Generating tarball for helm chart: {chart["name"]} error!'
                    )
                    return ret

            # 4. Generating armada manifest
            ret = self._gen_armada_manifest()
            if ret:
                print('Armada manifest generated!')
            else:
                print('Armada manifest generation failed!')
                return ret

            # 5. Generating metadata file
            ret = self._gen_metadata(self._app['outputArmadaDir'])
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
                print(
                    f'Armada App tarball generated at {self._app["outputArmadaDir"]}/{ret}'
                )
                print('')
            else:
                print('Checksum and App tarball generation failed!')
                return ret

            return ret

    # TODO: Validate values
    def _validate_app_values(self, app_data):  # pylint: disable=unused-argument
        return True

    # TODO: Validate values
    def _validate_manifest_values(
        self, manifest_data
    ):  # pylint: disable=unused-argument
        return True

    # TODO: Validate values
    def _validate_chartgroup_values(
        self, chartgroup_data
    ):  # pylint: disable=unused-argument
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

    def _create_armada_dir(self):
        if not os.path.exists(self._app['outputArmadaDir']):
            os.makedirs(self._app['outputArmadaDir'])
        if not os.path.exists(self._app['outputArmadaChartDir']):
            os.makedirs(self._app['outputArmadaChartDir'])

    def _gen_armada_manifest(self):
        '''Sub-process of app generation. Generate application manifest file.'''
        # check manifest file existance
        app_yaml_file = f'{self._app["appName"]}.yaml'
        manifest_file = os.path.join(self._app['outputArmadaDir'], app_yaml_file)
        if os.path.exists(manifest_file):
            os.remove(manifest_file)

        # update schema path to abspath
        chart_template = os.path.join(
            constants.APP_GEN_PY_PATH, constants.ARMADA_CHART_TEMPLATE
        )
        chartgroup_template = os.path.join(
            constants.APP_GEN_PY_PATH, constants.ARMADA_CHARTGROUP_TEMPLATE
        )
        manifest_template = os.path.join(
            constants.APP_GEN_PY_PATH, constants.ARMADA_MANIFEST_TEMPLATE
        )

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
                    # substitute template values and blocks
                    self._write_values_and_blocks(f, line, a_chart)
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
                    self._write_values_and_blocks(f, line, chartgroup)

        # generate manifest schema
        try:
            with open(manifest_template, 'r', encoding='utf-8') as f:
                manifest_schema = f.readlines()
        except FileNotFoundError:
            print(f'File {manifest_template} not found')
            return False
        with open(manifest_file, 'a', encoding='utf-8') as f:
            # only one manifest in an application
            manifest = self._manifest
            # substitute values
            for line in manifest_schema:
                self._write_values_and_blocks(f, line, manifest)

        return True

    # Fetch info from helm chart to fill
    # the values that needs to be substituted
    # Below info are needed:
    # - waitLabelKey
    # - chartArcname
    def _fetch_info_from_chart(self, chart_idx):
        a_chart = self._chart[chart_idx]
        bin_fetch_script = os.path.join(
            constants.APP_GEN_PY_PATH, constants.BIN_FETCH_CHART_INFO
        )
        # waitLabelKey
        # search for the key of label which indicates '.Release.Name'
        # within deployment, statefulset, daemonset yaml file
        cmd = [bin_fetch_script, 'waitlabel', a_chart['path']]
        subproc = subprocess.run(
            cmd, env=os.environ.copy(), stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )

        if subproc.returncode == 0:
            output = str(subproc.stdout, encoding='utf-8')
            if output.strip():
                a_chart['waitLabelKey'] = output.strip()

        if 'waitLabelKey' not in a_chart:
            print(
                f'The label which indicates .Release.Name is not found in {a_chart["name"]}.'
            )
            return False

        # chartArcname is the helm chart name in Chart.yaml
        # it is used as tarball arcname during helm package
        cmd = [bin_fetch_script, 'chartname', a_chart['path']]
        subproc = subprocess.run(
            cmd, env=os.environ.copy(), stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )

        if subproc.returncode == 0:
            output = str(subproc.stdout, encoding='utf-8')
            if output.strip():
                a_chart['chartArcname'] = output.strip()

        if 'chartArcname' not in a_chart:
            print(
                f'The name within Chart.yaml of chart {a_chart["name"]} folder is not found'
            )
            return False

        return True
