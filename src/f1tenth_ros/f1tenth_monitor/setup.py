from glob import glob
from setuptools import setup

setup(
    name='f1tenth_monitor', version='0.1.0',
    description='Map localization, laser and trajectory monitoring for F1TENTH',
    packages=['f1tenth_monitor'],
    package_data={'f1tenth_monitor': ['web/*.html', 'web/*.css', 'web/*.js']},
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/f1tenth_monitor']),
        ('share/f1tenth_monitor', ['package.xml']),
        ('share/f1tenth_monitor/launch', glob('launch/*.py')),
        ('share/f1tenth_monitor/config', glob('config/*')),
    ],
    install_requires=['setuptools'], zip_safe=False,
    maintainer='Team 2', maintainer_email='jiwonoverthemoon@gmail.com', license='MIT',
    entry_points={'console_scripts': [
        'track_monitor = f1tenth_monitor.ros_node:main',
        'monitor_preview = f1tenth_monitor.preview:main',
        'prepare_monitor_replay = f1tenth_monitor.prepare_replay:main',
        'monitor_bag_player = f1tenth_monitor.bag_player:main',
    ]},
)
