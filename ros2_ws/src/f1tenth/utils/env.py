'''
    This F1Wrapper is for 
        1. usage issue (gymnasium style)
        2. define observation & action space
        3. observation processing (concatenate lidar + other properties)
        
        ->  outputs of step function should have (n_agents, dim) shape
            ex) observations, rewards, terminates, truncates, infos = env.step([agent_1_action, 
                                                                                agent_2_action,
                                                                                ,,,
                                                                                agent_n_action])
'''

from collections import deque
import numpy as np
import gymnasium as gym
from gymnasium import spaces

EPS = 1e-8

def unnormalize_speed(value, minimum, maximum):
    temp_a = (maximum - minimum)/2.0
    temp_b = (maximum + minimum)/2.0
    temp_a = np.ones_like(value)*temp_a
    temp_b = np.ones_like(value)*temp_b
    return temp_a*value + temp_b



def steady_curvature_gain(v, p):
    """steady-state path curvature per rad of steering of the gym single-track model (no acceleration):
    solves d(yaw rate)/dt = d(slip)/dt = 0 for unit steering; curvature = yaw rate / v (slip constant)."""
    g, mu, m, I, lf, lr, Cf, Cr = 9.81, p['mu'], p['m'], p['I'], p['length_f'], p['length_r'], p['C_Sf'], p['C_Sr']
    Ff, Fr = g * lr, g * lf
    out = []
    for vi in np.atleast_1d(v):
        c1, c2 = mu * m / (I * (lf + lr)), mu / (vi * (lr + lf))
        A = np.array([[-c1 * (lf * lf * Cf * Ff + lr * lr * Cr * Fr) / vi, c1 * (lr * Cr * Fr - lf * Cf * Ff)],
                      [c2 * (Cr * Fr * lr - Cf * Ff * lf) / vi - 1.0, -c2 * (Cr * Fr + Cf * Ff)]])
        r, _ = np.linalg.solve(A, -np.array([c1 * lf * Cf * Ff, c2 * Cf * Ff]))
        out.append(r / vi)
    return np.array(out)

class F1Wrapper(gym.Wrapper):
    def __init__(self, args, maps, render_mode=None) -> None:
        
        # physics substeps: the gym's single-track model is numerically unstable just above 0.5 m/s
        # (where it switches from the kinematic model) at a 25 ms RK4 step, so the yaw blows up when
        # the car spends time at low speed. The policy still acts every args.timestep (25 ms, LiDAR
        # rate); the physics runs physics_substeps steps of timestep / physics_substeps each.
        self.substeps = max(1, int(args.get('physics_substeps', 1)))
        gym_args = type(args)(args)  # EasyDict copy (dict.copy would drop attribute access)
        gym_args.timestep = args.timestep / self.substeps
        gym_args.max_episode_steps = args.max_episode_steps * self.substeps
        self._env = gym.make("f1tenth_gym:f1tenth-v0", 
                            args=gym_args,
                            maps=maps,
                            render_mode=render_mode)
        super().__init__(self._env)
        for agent in self._env.unwrapped.sim.agents:  # keep the steering delay at 2 control steps (50 ms)
            agent.steer_buffer_size = 2 * self.substeps
        self.show_centerline = args.show_centerline

        # for control
        self.max_speed = args.max_speed
        self.min_speed = args.min_speed
        self.max_steer = args.max_steer

        # real-car steering limit: at speed the real car turns much less than the commanded angle
        # (front tyres slide). Commands are clipped to a speed-dependent limit chosen so the sim
        # model turns like the real car (see configs/task/f1tenth.yaml); real_steer_rand scales
        # the table per episode (+-) for robustness.
        self.real_steer = bool(args.get('real_steer', False))
        self.real_steer_v = np.asarray(args.get('real_steer_v', [0.0, 1.3, 2.1, 2.7, 3.5]), float)
        self.real_steer_rad = np.asarray(args.get('real_steer_rad', [0.48, 0.48, 0.364, 0.34, 0.331]), float)
        self.real_steer_rand = float(args.get('real_steer_rand', 0.0))
        self.real_steer_scale = 1.0
        # real-car grip: the sim tyres are linear and never saturate, so above ~3 m/s the steering table alone lets the
        # sim car corner far harder than the real car (12/07-12/09 data: ~9.2 m/s^2 at full lock, 3-4 m/s). The
        # steering command is also clipped to the angle that gives real_grip m/s^2 in the sim model's steady state;
        # real_grip_rand scales it per episode (+-). Off when real_grip is not set.
        self.real_grip = args.get('real_grip', None)
        self.real_grip_rand = float(args.get('real_grip_rand', 0.0))
        self.real_grip_scale = 1.0
        if self.real_grip is not None:
            self.grip_v = np.linspace(0.5, 12.0, 116)
            self.grip_gain = steady_curvature_gain(self.grip_v, args)  # curvature per rad of steering
        self.speed = 0.0
        self._rng = np.random.default_rng()

        # real-car acceleration limit: the sim car accelerates/brakes at up to a_max (9.51 m/s^2),
        # the real car at ~3 / ~4 m/s^2 (12/07 SLAM). The gym's speed controller is proportional
        # (accel = kp * (command - speed)), so the command passed to it is kept within
        # speed + a_acc / kp_acc and speed - a_brk / kp_brk.
        self.real_accel = bool(args.get('real_accel', False))
        self.real_a_acc = float(args.get('real_a_acc', 3.5))
        self.real_a_brk = float(args.get('real_a_brk', 5.5))
        self.real_accel_rand = float(args.get('real_accel_rand', 0.0))
        self.real_accel_scale = 1.0
        self.kp_acc = 10.0 * args.a_max / args.v_max     # gym pid_accl gains
        self.kp_brk = 10.0 * args.a_max / (-args.v_min)

        # for spaces
        self.obs_dim = args.obs_dim
        self.action_dim = args.action_dim
        self.observation_space = spaces.Box(-np.inf*np.ones(self.obs_dim), np.inf*np.ones(self.obs_dim), dtype=np.float32)
        self.action_space = spaces.Box(-np.ones(self.action_dim), np.ones(self.action_dim), dtype=np.float32)

    def steer_limit(self, speed):
        '''largest steering angle (rad) the real car can use at this speed'''
        lim = np.interp(abs(speed), self.real_steer_v, self.real_steer_rad) * self.real_steer_scale
        if self.real_grip is not None:
            v = max(abs(speed), 0.5)
            lim = min(lim, self.real_grip * self.real_grip_scale / (v * v * np.interp(v, self.grip_v, self.grip_gain)))
        return min(lim, self.max_steer)

    def limit_speed_command(self, cmd):
        '''speed command for the gym that keeps acceleration within the real car's limits'''
        k = self.real_accel_scale
        return float(np.clip(cmd, self.speed - k * self.real_a_brk / self.kp_brk, self.speed + k * self.real_a_acc / self.kp_acc))

    def _reset_pose(self, obs_dict):
        # collision
        self.collision = obs_dict['collisions'][0]
        self.speed = float(obs_dict['linear_vels_x'][0])
        
        # cartesian coordinate pose
        poses_x, poses_y, poses_theta = obs_dict['poses_x'][0], obs_dict['poses_y'][0], obs_dict['poses_theta'][0]
        self.position = np.stack([poses_x, poses_y]).T
        self.yaw = obs_dict['poses_theta'][0]
        
        # frenet coordinate pose
        poses_s, poses_d, poses_phi = 0, 0, 0
        s, ey, phi = self._env.track.cartesian_to_frenet2(poses_x, poses_y, poses_theta)
        poses_s = s
        poses_d = ey
        poses_phi = phi
        self.position_frenet = np.stack([poses_s, poses_d]).T
        self.yaw_frenet = poses_phi

    def _step_pose(self, obs_dict):
        # collision
        self.collision = obs_dict['collisions'][0]
        self.speed = float(obs_dict['linear_vels_x'][0])
        
        # cartesian coordinate pose
        poses_x, poses_y, poses_theta = obs_dict['poses_x'][0], obs_dict['poses_y'][0], obs_dict['poses_theta'][0]
        self.position = np.stack([poses_x, poses_y]).T
        self.yaw = obs_dict['poses_theta'][0]
        
        poses_s, poses_d, poses_phi = 0, 0, 0
        s, ey, phi = self._env.track.cartesian_to_frenet2(poses_x, poses_y, poses_theta)
        poses_s = s
        poses_d = ey
        poses_phi = phi
        
        # assume that vehicle can't complete 1 cycle in single step
        self.delta_s = poses_s - self.position_frenet[0]
        total_track_s = self._env.track.centerline.spline.s[-1]
        if abs(self.delta_s) > total_track_s/2.0 and self.delta_s < 0:
            # if vehicle moved from spline endpoint to spline startpoint
            self.delta_s += total_track_s
                        
        # frenet coordinate pose
        self.position_frenet = np.stack([poses_s, poses_d]).T
        self.yaw_frenet = poses_phi

    def reset(self, **kwargs):
        self.history = deque(maxlen=10)
        if self.real_steer_rand > 0:
            self.real_steer_scale = 1.0 + self._rng.uniform(-self.real_steer_rand, self.real_steer_rand)
        if self.real_accel_rand > 0:
            self.real_accel_scale = 1.0 + self._rng.uniform(-self.real_accel_rand, self.real_accel_rand)
        if self.real_grip_rand > 0:
            self.real_grip_scale = 1.0 + self._rng.uniform(-self.real_grip_rand, self.real_grip_rand)
        obs_dict, info = self._env.reset(**kwargs)
        if self.show_centerline:
            self._env.unwrapped.add_render_callback(self._env.track.centerline.render_waypoints)
        self._reset_pose(obs_dict)
        obs = self.getObs(obs_dict, reset=True)
        info['obs_dict'] = obs_dict
        return obs, info
    
    # ============================ implement here ============================ #
    # TODO
    # You need to implement your own reward function.
    def calc_reward(self):        
        # forward reward
        forward_reward = 1.0

        # collison cost
        collision_cost = 10.0 if self.collision else 0.0 
        
        # final reward
        reward = forward_reward - collision_cost
        reward_dict = {'forward_reward': forward_reward,
                       'collision_cost': collision_cost}
        return reward, reward_dict
    # ======================================================================== #
        
    def step(self, action:np.array):
        '''
            Original env's action : [desired steer, desired speed]
                                    steer : -1(left) ~ 1(right)
                                    speed : ~inf ~ inf

            Changed to:             [desired steer, normalized speed]
                                    steer : -1(left) ~ 1(right)
                                    speed : -1 ~ 1              -> multiplied by self.max_speed
        '''
        steer_cmd = action[0] * self.max_steer
        speed_cmd = float(unnormalize_speed(action[1], self.min_speed, self.max_speed))
        term_any = trunc_any = False
        for _ in range(self.substeps):
            _action = action.copy()
            _action[0] = steer_cmd
            if self.real_steer:
                lim = self.steer_limit(self.speed)
                _action[0] = np.clip(_action[0], -lim, lim)
            _action[1] = self.limit_speed_command(speed_cmd) if self.real_accel else speed_cmd
            obs_dict, _, terminate, truncate, info = self._env.step(_action)
            self.speed = float(obs_dict['linear_vels_x'][0])
            term_any, trunc_any = term_any or terminate, trunc_any or truncate
            # keep substepping after the gym's lap-count 'done' (callers may drive on); stop on a crash
            if obs_dict['collisions'][0] or truncate:
                break
        terminate, truncate = term_any, trunc_any
        self._step_pose(obs_dict)
        obs = self.getObs(obs_dict)
        reward, reward_dict = self.calc_reward()
        info['obs_dict'] = obs_dict
        info.update(reward_dict)
        return obs, reward, terminate, truncate, info
    
    # ============================ implement here ============================ #
    # TODO
    # You need to implement your own observation.
    def getObs(self, obs_dict, reset=False):
        '''
            Original observation is dictionary with keys:
                === key ====     === shape ===
                'ego_idx'       | int
                'scans'         | (num_agents, 1080)
                'poses_x'       | (num_agents,)
                'poses_y'       | (num_agents,)
                'poses_theta'   | (num_agents,)
                'linear_vels_x' | (num_agents,)
                'linear_vels_y' | (num_agents,)
                'ang_vels_z'    | (num_agents,)
                'collisions'    | (num_agents,)
                'lap_times'     | (num_agents,)
                'lap_counts'    | (num_agents,)
            
            ==> Changed to include only scans
        '''
        scan = np.array(obs_dict['scans']).reshape(-1)      # raw lidar value
        observation = scan

        return observation
    # ======================================================================== #

    def render(self):
        return self._env.render()

    def close(self):
        self._env.close()
