from launch import LaunchDescription
from launch_ros.actions import Node
from launch.substitutions import Command
from launch.substitutions import LaunchConfiguration
from launch.actions import DeclareLaunchArgument
from launch.actions import IncludeLaunchDescription, OpaqueFunction
from launch.conditions import IfCondition
from launch_xml.launch_description_sources import XMLLaunchDescriptionSource
from ament_index_python.packages import get_package_share_directory
import os
import yaml
import argparse
import sys

def _launch_agent(context):
    # Merge the named-node YAML and launch overrides before giving ROS one
    # parameter source. Avoid competing named-node and wildcard YAML entries.
    config_path = LaunchConfiguration('agent_config').perform(context)
    with open(config_path) as stream:
        config = yaml.safe_load(stream)
    parameters = dict(config['agent_node']['ros__parameters'])
    dry_run = LaunchConfiguration('dry_run').perform(context).lower()
    if dry_run not in ('true', 'false'):
        raise ValueError('dry_run must be true or false')
    parameters.update({
        'project_root': LaunchConfiguration('project_root').perform(context),
        'dry_run': dry_run == 'true',
    })
    policy_file = LaunchConfiguration('policy_file').perform(context).strip()
    if policy_file:
        parameters['policy_file'] = policy_file
    device = LaunchConfiguration('agent_device').perform(context).strip()
    if device:
        if device not in ('auto', 'cpu', 'cuda', 'cuda:0'):
            raise ValueError('agent_device must be auto, cpu, cuda or cuda:0')
        parameters['device'] = device
    backend = LaunchConfiguration('agent_backend').perform(context).strip()
    if backend:
        if backend not in ('torchscript', 'split'):
            raise ValueError('agent_backend must be torchscript or split')
        parameters['policy_backend'] = backend
    compensation_file = LaunchConfiguration('response_compensation_file').perform(context).strip()
    if compensation_file:
        parameters['response_compensation_file'] = compensation_file
    compensation_mode = LaunchConfiguration('response_compensation_mode').perform(context).strip()
    if compensation_mode:
        if compensation_mode not in ('shadow', 'active'):
            raise ValueError('response_compensation_mode must be shadow or active')
        parameters['response_compensation_mode'] = compensation_mode
    limiter = LaunchConfiguration('enable_speed_limiter').perform(context).strip().lower()
    if limiter:
        if limiter not in ('true', 'false'):
            raise ValueError('enable_speed_limiter must be true or false')
        parameters['enable_speed_limiter'] = limiter == 'true'
    keyboard = LaunchConfiguration('keyboard_control').perform(context).strip().lower()
    if keyboard:
        if keyboard not in ('true', 'false'):
            raise ValueError('keyboard_control must be true or false')
        parameters['keyboard_control'] = keyboard == 'true'
    assist = LaunchConfiguration('left_turn_assist').perform(context).strip().lower()
    if assist:
        if assist not in ('true', 'false'):
            raise ValueError('left_turn_assist must be true or false')
        parameters['left_turn_assist'] = assist == 'true'
    for key in ('speed_limit', 'max_acceleration', 'max_deceleration',
                'response_compensation_experimental_max_speed',
                'left_assist_steer', 'left_assist_speed',
                'left_assist_front_distance', 'left_assist_left_distance',
                'left_assist_front_min_distance', 'left_assist_model_steer_max'):
        override = LaunchConfiguration(key).perform(context).strip()
        if override:
            parameters[key] = float(override)
    return [Node(
        package='f1tenth_stack', executable='agent_node', name='agent_node',
        prefix=LaunchConfiguration('agent_python'),
        output='screen', parameters=[parameters])]

def generate_launch_description():
    
    vesc_config = os.path.join(
        get_package_share_directory('f1tenth_stack'),
        'config',
        'vesc.yaml'
    )
    sensors_config = os.path.join(
        get_package_share_directory('f1tenth_stack'),
        'config',
        'sensors.yaml'
    )
    mux_config = os.path.join(
        get_package_share_directory('f1tenth_stack'),
        'config',
        'mux.yaml'
    )
    agent_config = os.path.join(
        get_package_share_directory('f1tenth_stack'),
        'config',
        'agent.yaml'
    )

    vesc_la = DeclareLaunchArgument(
        'vesc_config',
        default_value=vesc_config,
        description='Descriptions for vesc configs')
    sensors_la = DeclareLaunchArgument(
        'sensors_config',
        default_value=sensors_config,
        description='Descriptions for sensor configs')
    mux_la = DeclareLaunchArgument(
        'mux_config',
        default_value=mux_config,
        description='Descriptions for ackermann mux configs')
    
    agent_la = DeclareLaunchArgument(
        'agent_config', default_value=agent_config,
        description='Policy model and observation configuration')
    enable_agent_la = DeclareLaunchArgument(
        'enable_agent', default_value='true',
        description='Start the LiDAR policy node')
    dry_run_la = DeclareLaunchArgument(
        'dry_run', default_value='true',
        description='Publish predictions only, without sending drive commands')
    project_root_la = DeclareLaunchArgument(
        'project_root',
        default_value=os.path.expanduser('~/Autonomous-Driving-2026-team2'),
        description='Repository root containing src/f1tenth')
    agent_python_la = DeclareLaunchArgument(
        'agent_python', default_value=sys.executable,
        description='Python interpreter with ROS 2 and PyTorch available')
    agent_device_la = DeclareLaunchArgument(
        'agent_device', default_value='',
        description='Optional policy execution device: auto, cpu or cuda:0')
    agent_backend_la = DeclareLaunchArgument(
        'agent_backend', default_value='',
        description='Optional policy execution: torchscript or Model26 split neural/controller')
    speed_limit_la = DeclareLaunchArgument(
        'speed_limit', default_value='', description='Override speed cap in m/s')
    policy_file_la = DeclareLaunchArgument(
        'policy_file', default_value='', description='Optional one-file TorchScript LiDAR policy')
    response_la = DeclareLaunchArgument(
        'response_compensation_file', default_value='',
        description='Optional identified response-correction JSON; empty disables correction')
    response_mode_la = DeclareLaunchArgument(
        'response_compensation_mode', default_value='',
        description='shadow logs candidate only (default); active applies experimental correction')
    response_experimental_la = DeclareLaunchArgument(
        'response_compensation_experimental_max_speed', default_value='',
        description='Explicit response speed extrapolation maximum (0 disables; up to 6m/s)')
    acceleration_la = DeclareLaunchArgument(
        'max_acceleration', default_value='', description='Override command acceleration in m/s^2')
    deceleration_la = DeclareLaunchArgument(
        'max_deceleration', default_value='', description='Override normal command deceleration in m/s^2')
    limiter_la = DeclareLaunchArgument(
        'enable_speed_limiter', default_value='',
        description='Override command slew limiting: true or false')
    keyboard_la = DeclareLaunchArgument(
        'keyboard_control', default_value='',
        description='Require l/s keyboard start/stop with heartbeat (default true)')
    assist_la = DeclareLaunchArgument(
        'left_turn_assist', default_value='',
        description='Opt-in local left-corridor rule; default false')
    assist_settings = [DeclareLaunchArgument(key, default_value='') for key in (
        'left_assist_steer', 'left_assist_speed',
        'left_assist_front_distance', 'left_assist_left_distance',
        'left_assist_front_min_distance', 'left_assist_model_steer_max')]
    ld = LaunchDescription([
        vesc_la, sensors_la, mux_la, agent_la, enable_agent_la,
        dry_run_la, project_root_la, agent_python_la, agent_device_la, agent_backend_la,
        speed_limit_la, acceleration_la, deceleration_la, policy_file_la, limiter_la,
        keyboard_la, assist_la, response_la, response_mode_la,
        response_experimental_la] + assist_settings)

    agent_node = OpaqueFunction(
        function=_launch_agent,
        condition=IfCondition(LaunchConfiguration('enable_agent')))
    key_to_ackermann_node = Node(
        package='f1tenth_stack',
        executable='keyboard_to_ackermann_drive',
        name='keyboard_to_ackermann_drive'
    )
    ackermann_to_vesc_node = Node(
        package='vesc_ackermann',
        executable='ackermann_to_vesc_node',
        name='ackermann_to_vesc_node',
        parameters=[LaunchConfiguration('vesc_config')]
    )
    vesc_to_odom_node = Node(
        package='vesc_ackermann',
        executable='vesc_to_odom_node',
        name='vesc_to_odom_node',
        parameters=[LaunchConfiguration('vesc_config')]
    )
    vesc_driver_node = Node(
        package='vesc_driver',
        executable='vesc_driver_node',
        name='vesc_driver_node',
        parameters=[LaunchConfiguration('vesc_config')]
    )
    throttle_interpolator_node = Node(
        package='f1tenth_stack',
        executable='throttle_interpolator',
        name='throttle_interpolator',
        parameters=[LaunchConfiguration('vesc_config')]
    )
    urg_node = Node(
        package='urg_node',
        executable='urg_node_driver',
        name='urg_node',
        parameters=[LaunchConfiguration('sensors_config')]
    )
    ackermann_mux_node = Node(
        package='ackermann_mux',
        executable='ackermann_mux',
        name='ackermann_mux',
        parameters=[LaunchConfiguration('mux_config')],
        remappings=[('ackermann_drive_out', 'ackermann_cmd')]
    )
    static_tf_node = Node(
        package='tf2_ros',
        executable='static_transform_publisher',
        name='static_baselink_to_laser',
        arguments=['0.13', '0.0', '0.153', '0.0', '0.0', '0.0', 'base_link', 'laser']
    )

    # finalize
    ld.add_action(key_to_ackermann_node)
    ld.add_action(ackermann_to_vesc_node)
    ld.add_action(vesc_to_odom_node)
    ld.add_action(vesc_driver_node)
    ld.add_action(urg_node)
    ld.add_action(ackermann_mux_node)
    ld.add_action(static_tf_node)
    ld.add_action(agent_node)

    return ld
