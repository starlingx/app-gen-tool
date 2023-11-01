## Variables for armada packaging
import getpass
import os

ARMADA_CHART_TEMPLATE = 'template_armada/armada-chart.template'
ARMADA_CHARTGROUP_TEMPLATE = 'template_armada/armada-chartgroup.template'
ARMADA_MANIFEST_TEMPLATE = 'template_armada/armada-manifest.template'
BIN_FETCH_CHART_INFO = 'scripts/fetch_chart_info.sh'

## Variables for FluxCD packaging
FLUX_KUSTOMIZATION_TEMPLATE = 'templates_flux/kustomization.template'
FLUX_BASE_TEMPLATES = 'templates_flux/base/'
FLUX_MANIFEST_TEMPLATE = 'templates_flux/fluxcd-manifest'
FLUX_COMMON_TEMPLATE = 'templates_plugins/common.template'
FLUX_HELM_TEMPLATE = 'templates_plugins/helm.template'
FLUX_KUSTOMIZE_TEMPLATE = 'templates_plugins/kustomize.template'
FLUX_LIFECYCLE_TEMPLATE = 'templates_plugins/lifecycle.template'


TEMP_USER_DIR = '/tmp/' + getpass.getuser() + '/'
APP_GEN_PY_PATH = os.path.split(os.path.realpath(__file__))[0]
