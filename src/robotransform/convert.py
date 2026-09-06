"""Compatibility facade. Use robochart_to_aadl or pipeline in new code."""

from robotransform.pipeline import generate_python as generate_python
from robotransform.robochart_to_aadl import (
    RoboChartInput as RoboChartInput,
)
from robotransform.robochart_to_aadl import (
    _aadl_packages_from_input as _aadl_packages_from_input,
)
from robotransform.robochart_to_aadl import (
    generate_aadl as generate_aadl,
)
from robotransform.robochart_to_aadl import (
    generate_aadl_bundle as generate_aadl_bundle,
)
from robotransform.robochart_to_aadl import (
    generate_aadl_files as generate_aadl_files,
)
from robotransform.robochart_to_aadl import (
    generate_aadl_model as generate_aadl_model,
)
from robotransform.robochart_to_aadl import (
    generate_aadl_trace_files as generate_aadl_trace_files,
)
from robotransform.robochart_to_aadl import (
    generate_logical_aadl as generate_logical_aadl,
)
from robotransform.robochart_to_aadl import (
    generate_messages_aadl as generate_messages_aadl,
)
from robotransform.robochart_to_aadl import (
    robocart_package_to_aadl_full as robocart_package_to_aadl_full,
)
