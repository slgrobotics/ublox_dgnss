"""
Created by OpenAI GPT-6 (Codex) on 2026-12-31. This code was generated
by AI and likely has not been reviewed by a human.

Check generic receiver launches against the shipped device profiles.

From the repository root with ROS 2 sourced, run

    python3 -m pytest -q ublox_dgnss/test/test_launch_profiles.py

No receiver is needed. Each case checks the resolved configuration or
the expected rejection of an F9R base. Failures identify the file and family.
"""
from pathlib import Path
import runpy
from unittest.mock import patch

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

from launch import LaunchContext
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch_ros.actions import ComposableNodeContainer
from launch_ros.utilities import evaluate_parameters
import pytest

ROOT = Path(__file__).resolve().parents[1]
GENERIC = sorted(p for p in (ROOT / 'launch').glob('ublox_*.launch.py')
                 if not p.name.startswith('ublox_x20'))


@pytest.mark.parametrize('path', GENERIC, ids=lambda p: p.name)
@pytest.mark.parametrize('family', ['F9P', 'F9R', 'X20P', 'X20D'])
def test_launch_profile(path, family):
    context = LaunchContext()
    if family != 'F9P':  # Exercise the default as well as case normalization.
        context.launch_configurations['device_family'] = family.lower()
    profile = ROOT / 'config' / f'{family.lower()}_ubx_config.toml'
    allowed = tomllib.loads(profile.read_text())['parameters']['include']

    # Capture component descriptions without starting any processes.
    with patch('launch_ros.actions.ComposableNodeContainer',
               wraps=ComposableNodeContainer) as container:
        description = runpy.run_path(str(path))['generate_launch_description']()
        for action in description.entities:
            if isinstance(action, DeclareLaunchArgument):
                action.execute(context)
            elif isinstance(action, OpaqueFunction):
                if family == 'F9R' and path.name.endswith('_base.launch.py'):
                    with pytest.raises(RuntimeError, match='F9R cannot serve as a base'):
                        action.execute(context)
                    container.assert_not_called()
                    return
                action.execute(context)

    receiver = container.call_args_list[0].kwargs['composable_node_descriptions'][0]
    params = {}
    for group in evaluate_parameters(context, receiver.parameters):
        assert not params.keys() & group.keys()
        params.update(group)
    assert params['DEVICE_FAMILY'] == family
    assert not {k for k in params if k.startswith('CFG') and k not in allowed}
    if 'mb+r' in path.name:
        assert params['CFG_UART2_BAUDRATE'] == 460800
        if 'rover' in path.name:
            assert params['CFG_UART2INPROT_RTCM3X'] is True
        else:
            assert params['CFG_UART2OUTPROT_RTCM3X'] is True
    elif 'fb+r_base' in path.name:
        assert params['CFG_TMODE_MODE'] == 1
    else:
        satellite = 'satellite' in path.name
        key = 'COR' if family.startswith('X') else 'RTCM'
        assert params[f'CFG_MSGOUT_UBX_RXM_{key}_USB'] == (20 if satellite else 1)
        if satellite:
            assert params['CFG_MSGOUT_UBX_RXM_COR_USB'] == 20
