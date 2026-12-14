import sys
from pathlib import Path


def prepare(node):
    node.declare_parameter('project_root', '')
    node.declare_parameter('speed_cap', 3.)
    node.declare_parameter('live', False)
    node.declare_parameter('solo', 'it0650')
    node.declare_parameter('gate', 'off')
    root = Path(node.get_parameter('project_root').value).resolve()
    if not (root/'car_lidar_trial/provenance.json').is_file():
        raise ValueError('The independent trial project root is required')
    sys.path.insert(0, str(root/'car_lidar_trial/tools'))
    from model_profile import Profile
    profile = Profile(node.get_parameter('solo').value, node.get_parameter('gate').value)
    if profile.ROOT != root:
        raise ValueError('Trial Python module resolved to a different worktree')
    p = profile.verify()
    from model_profile import checked_cap
    cap = checked_cap(node.get_parameter('speed_cap').value)
    return profile, p, cap


def main_node(cls, args=None):
    import rclpy
    rclpy.init(args=args)
    node = None
    try:
        node = cls()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            if hasattr(node, 'stop_output') and rclpy.ok():
                node.stop_output()
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
