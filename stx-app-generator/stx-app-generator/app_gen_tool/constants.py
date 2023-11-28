"""Declare Constants for Repository Here."""
# Variables for armada packaging
import getpass
import os

# Variables for Aramada packaging
ARMADA_CHART_TEMPLATE = os.path.join('templates_armada', 'armada-chart.template')
ARMADA_CHARTGROUP_TEMPLATE = os.path.join('templates_armada', 'armada-chartgroup.template')
ARMADA_MANIFEST_TEMPLATE = os.path.join('templates_armada', 'armada-manifest.template')

# Variables for FluxCD packaging
FLUXCD_KUSTOMIZATION_TEMPLATE = os.path.join('templates_fluxcd', 'kustomization.template')
FLUXCD_BASE_TEMPLATES = os.path.join('templates_fluxcd', 'base')
FLUXCD_MANIFEST_TEMPLATE = os.path.join('templates_fluxcd', 'fluxcd-manifest')
FLUXCD_COMMON_TEMPLATE = os.path.join('templates_plugins', 'common.template')
FLUXCD_HELM_TEMPLATE = os.path.join('templates_plugins', 'helm.template')
FLUXCD_KUSTOMIZE_TEMPLATE = os.path.join('templates_plugins', 'kustomize.template')
FLUXCD_LIFECYCLE_TEMPLATE = os.path.join('templates_plugins', 'lifecycle.template')

# Other variables
BIN_FETCH_CHART_INFO = os.path.join('scripts', 'fetch_chart_info.sh')
TEMP_USER_DIR = os.path.join('tmp', getpass.getuser())
APP_GEN_PY_PATH = os.path.split(os.path.realpath(__file__))[0]
