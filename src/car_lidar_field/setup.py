from glob import glob
from setuptools import setup

setup(name='car_lidar_field', version='0.1.0', packages=['car_lidar_field'],
      data_files=[('share/ament_index/resource_index/packages', ['resource/car_lidar_field']),
                  ('share/car_lidar_field', ['package.xml']),
                  ('share/car_lidar_field/launch', glob('launch/*.py'))],
      install_requires=['setuptools'], zip_safe=True,
      entry_points={'console_scripts': [
          'trial_policy = car_lidar_field.policy_node:main',
          'trial_guard = car_lidar_field.guard_node:main',
          'trial_keyboard = car_lidar_field.keyboard:main']})
