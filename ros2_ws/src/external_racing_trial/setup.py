from glob import glob
from setuptools import setup

setup(name='external_racing_trial', version='0.1.0', packages=['external_racing_trial'],
      data_files=[('share/ament_index/resource_index/packages', ['resource/external_racing_trial']),
                  ('share/external_racing_trial', ['package.xml']),
                  ('share/external_racing_trial/launch', glob('launch/*.py'))],
      install_requires=['setuptools'], zip_safe=True,
      entry_points={'console_scripts': [
          'trial_policy = external_racing_trial.policy_node:main',
          'trial_guard = external_racing_trial.guard_node:main',
          'trial_keyboard = external_racing_trial.keyboard:main']})
