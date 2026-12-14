"""Execution location chosen by the user: lab WSL, never the local laptop."""
import platform
import socket

LAB_HOSTNAME = 'DESKTOP-G6LDQDH'


def require_lab():
    host = socket.gethostname().split('.')[0]
    kernel = platform.release()
    if host.casefold() != LAB_HOSTNAME.casefold() or 'microsoft' not in kernel.casefold():
        raise RuntimeError('Training and simulation are restricted to lab WSL %s. '
                           'Current host: %s; kernel: %s. No local execution permitted.'
                           % (LAB_HOSTNAME, host, kernel))


def require_gpu_training(device):
    require_lab()
    if not str(device).startswith('cuda'):
        raise RuntimeError('Training must use the lab GPU; select --device cuda:0')
