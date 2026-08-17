# FIXED: Borunte Robot WebSocket Server - Stable Connections
# this code is with sending responses to the client pattern is completed or not and e for emetger   and r for release emergency
# This code is designed to run a WebSocket server that communicates with a Borunte robot.
import asyncio
import copy
import json
import math
import socket
import subprocess
import time
import threading
from datetime import datetime

try:
    import websockets
except ImportError:
    subprocess.check_call(["pip", "install", "websockets"])
    import websockets

# Robot Configuration
ROBOT1_IP = "192.168.4.4"
ROBOT_PORT = 502
# HTML (robot_tester.html) uses WebSocket
WS_HOST = "0.0.0.0"
WS_PORT = 12345
# Unity (SocketClient / TcpClient) uses raw TCP — NOT WebSocket
TCP_HOST = "0.0.0.0"
TCP_PORT = 5555
# Arduino scoreboard (TF-Mini hoop detector) over UDP
SCORE_ARDUINO_IP = "192.168.4.3"
SCORE_ARDUINO_PORT = 8888  # PC → Arduino (s / r)
SCORE_LISTEN_HOST = "0.0.0.0"
SCORE_LISTEN_PORT = 8889  # Arduino → PC (s:<score>)
connected_clients = set()
# Active Unity raw-TCP writers (StreamWriter)
tcp_clients = set()
# Shared across HTML WebSocket + Unity TCP clients
movement_task = None
# After release_emergency, block patterns until Home is sent manually.
require_home_after_release = False
# UDP scoreboard socket (set in run_servers)
_score_udp_sock = None
_main_loop = None

# Robot Movement Patterns
Home = [
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "588.959",
            "m1": "0.386",
            "m2": "1251.569",
            "m3": "-0.001",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "25.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    }
]

# Basketball hoop patterns (BRTIRUS1820A) — safe test speed 30%
# Orientation: U=0.000, V=90.000, W=0.000
rise_dip = [
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "588.959",
            "m1": "0.386",
            "m2": "1251.569",
            "m3": "-0.001",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "60.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    # top
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.712",
            "m1": "0.757",
            "m2": "2001.442",
            "m3": "0.000",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "60.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "588.959",
            "m1": "0.386",
            "m2": "1251.569",
            "m3": "-0.001",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "60.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    # top
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.712",
            "m1": "0.757",
            "m2": "2001.442",
            "m3": "0.000",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "60.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "588.959",
            "m1": "0.386",
            "m2": "1251.569",
            "m3": "-0.001",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "60.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
]

sway = [
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "730.706",
            "m1": "-157.422",
            "m2": "1939.258",
            "m3": "0.000",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "730.905",
            "m1": "-473.450",
            "m2": "1939.181",
            "m3": "0.000",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "730.927",
            "m1": "438.440",
            "m2": "1939.176",
            "m3": "0.000",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "730.706",
            "m1": "-157.422",
            "m2": "1939.258",
            "m3": "0.000",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
]

# cross is defined after named teach poses (topleft/topright/bleft/bright/top)

triangle = [
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.649",
            "m1": "0.757",
            "m2": "1324.292",
            "m3": "0.000",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.712",
            "m1": "-474.997",
            "m2": "1324.296",
            "m3": "0.000",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.748",
            "m1": "0.740",
            "m2": "2001.434",
            "m3": "0.000",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.654",
            "m1": "502.802",
            "m2": "1324.305",
            "m3": "0.000",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.649",
            "m1": "0.757",
            "m2": "1324.292",
            "m3": "0.000",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
]


def _line_pose(x, y, z, speed="50.0"):
    """Single LINE pose (action 10) at fixed hoop orientation U=0 V=90 W=0."""
    return [
        {
            "oneshot": "1",
            "emptyList": "1",
            "action": "10",
            "params": {
                "m0": str(x),
                "m1": str(y),
                "m2": str(z),
                "m3": "0.000",
                "m4": "90.000",
                "m5": "0.000",
            },
            "speed": speed,
            "delay": "0.0",
            "tool": "0",
            "coord": "0",
            "smooth": "3",
        }
    ]


def _with_speed(pattern, speed="80.0"):
    """Deep-copy a pattern and set every step speed (avoids mutating shared poses)."""
    out = copy.deepcopy(pattern)
    for step in out:
        step["speed"] = speed
    return out


# Individual teach poses from basket_ball_1 recording (one tap = one move)
center = _line_pose("548.819", "0.761", "1597.348")  # CENTR
bleft = _line_pose("548.689", "-474.982", "1324.298")  # b left
bright = _line_pose("548.656", "502.785", "1324.288")  # b right
top = _line_pose("548.712", "0.757", "2001.442")  # top / max height
bottom = _line_pose("548.652", "0.762", "1324.291")  # bottom
leftmax = _line_pose("732.779", "-515.068", "1891.395")  # left max / t LEFT
rightmax = _line_pose("548.847", "477.216", "1942.201")  # right max / R TOP
topleft = _line_pose("730.905", "-473.450", "1939.181")  # top left
topright = _line_pose("730.927", "438.440", "1939.176")  # top right
swayctr = _line_pose("730.706", "-157.422", "1939.258")  # sway center
mid = _line_pose("548.906", "477.315", "1550.397")  # RIGHT LEFT MIDDLE

# Cross — top left → top right → bottom left → bottom right → top max
cross = _with_speed(topleft + topright + bleft + bright + top, "80.0")
# Show-sequence triangle (defined earlier) — full pattern at 80%
triangle = _with_speed(triangle, "80.0")

# Free Path home (joint space) — teach pendant "h free"
# action 4 = Free Path; m0–m5 = j1–j6 degrees
free_home = [
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "4",
        "params": {
            "m0": "0.007",
            "m1": "48.123",
            "m2": "-30.691",
            "m3": "-0.073",
            "m4": "-17.430",
            "m5": "0.068",
        },
        "speed": "80.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
]


# Top Tilt show — teach pendant "#58:63 top tilt" + follow-on sweep
# Image order 1 → 2 → 3 (all Line3D / action 10). Speed 10% (UVW orientation moves).
top_tilt = [
    # --- 1) top tilt ---
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.737",
            "m1": "0.755",
            "m2": "2001.439",
            "m3": "0.016",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    # --- 2) mid sweep ---
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.813",
            "m1": "-469.110",
            "m2": "1697.135",
            "m3": "0.020",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.860",
            "m1": "-486.529",
            "m2": "1697.097",
            "m3": "-21.223",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.889",
            "m1": "529.251",
            "m2": "1697.100",
            "m3": "0.023",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    # --- 3) top tilt again ---
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.737",
            "m1": "0.755",
            "m2": "2001.439",
            "m3": "0.016",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.794",
            "m1": "0.757",
            "m2": "2001.431",
            "m3": "90.020",
            "m4": "79.677",
            "m5": "90.004",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.821",
            "m1": "0.757",
            "m2": "2001.430",
            "m3": "-89.986",
            "m4": "77.923",
            "m5": "-90.004",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.764",
            "m1": "0.736",
            "m2": "1697.121",
            "m3": "0.024",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
]

# Front Tilt — teach pendant "front tilt start" … "front tilt end"
# Image order 1→2→3. LINE action 10, speed 30%.
# Pendant DLY 3.000s commands are applied as delays on their preceding poses.
front_tilt = [
    # --- 1) front tilt start ---
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.654",
            "m1": "0.765",
            "m2": "1795.132",
            "m3": "0.021",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.719",
            "m1": "0.753",
            "m2": "1795.118",
            "m3": "-179.975",
            "m4": "62.575",
            "m5": "-179.997",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.740",
            "m1": "0.754",
            "m2": "2001.447",
            "m3": "0.023",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.951",
            "m1": "0.752",
            "m2": "1864.672",
            "m3": "-179.987",
            "m4": "85.748",
            "m5": "179.991",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    # --- 2) ---
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.991",
            "m1": "0.750",
            "m2": "1864.677",
            "m3": "-179.978",
            "m4": "72.470",
            "m5": "179.998",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {  # 80:85
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "690.635",
            "m1": "-396.592",
            "m2": "1885.226",
            "m3": "179.907",
            "m4": "87.585",
            "m5": "179.886",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {  # 81:87
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "690.767",
            "m1": "-396.660",
            "m2": "1884.680",
            "m3": "160.960",
            "m4": "87.439",
            "m5": "-178.366",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {  # 82:88
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "690.960",
            "m1": "41.852",
            "m2": "1884.624",
            "m3": "-163.749",
            "m4": "87.253",
            "m5": "-159.831",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    # --- 3) through front tilt end ---
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "691.035",
            "m1": "522.852",
            "m2": "1884.610",
            "m3": "-163.760",
            "m4": "87.257",
            "m5": "-159.846",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {  # 84:89
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "691.116",
            "m1": "522.948",
            "m2": "1884.564",
            "m3": "-162.442",
            "m4": "87.424",
            "m5": "-172.482",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "690.978",
            "m1": "57.080",
            "m2": "1884.620",
            "m3": "178.990",
            "m4": "87.453",
            "m5": "-175.489",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
]

# Crown Start — teach pendant "#127:143 CRWN STRT" … END
# LINE action 10. Pendant tags kept as ## index comments. Speed 50%.
# First pendant pose is already top max (Z≈2001) — no extra top prepend.
crown_start = [
    # ## 128:144
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.784",
            "m1": "0.759",
            "m2": "2001.441",
            "m3": "11.049",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    # ## 129:146
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "733.026",
            "m1": "-322.667",
            "m2": "1891.290",
            "m3": "-79.102",
            "m4": "69.602",
            "m5": "-90.001",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    # ## 130:147
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.731",
            "m1": "0.743",
            "m2": "2001.443",
            "m3": "0.013",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "100.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": None,
    },
    # ## 131:148
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.930",
            "m1": "411.911",
            "m2": "1942.172",
            "m3": "60.046",
            "m4": "75.594",
            "m5": "48.387",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.731",
            "m1": "0.743",
            "m2": "2001.443",
            "m3": "0.013",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "100.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": None,
    },
]
crown_start = _with_speed(crown_start, "80.0")

# Start (STAR STRT) — teach pendant "#118:132 STAR STRT" … ST 2
# LINE action 10. Pendant tags kept as ## index comments. Speed 50%. Smooth 3.
star_start = [
    # ## 119:133
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.755",
            "m1": "-475.027",
            "m2": "1324.264",
            "m3": "90.005",
            "m4": "79.436",
            "m5": "90.016",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    # ## 120:135
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.804",
            "m1": "0.738",
            "m2": "2001.431",
            "m3": "-6.192",
            "m4": "72.132",
            "m5": "-6.519",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    # ## 121:136
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.899",
            "m1": "0.743",
            "m2": "2001.422",
            "m3": "42.080",
            "m4": "67.177",
            "m5": "39.132",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    # ## 122:137
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.927",
            "m1": "0.747",
            "m2": "2001.421",
            "m3": "-46.288",
            "m4": "65.199",
            "m5": "-44.163",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    # ## 123:138
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.672",
            "m1": "502.819",
            "m2": "1324.311",
            "m3": "-89.990",
            "m4": "69.840",
            "m5": "-107.356",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    # ## 124:139
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "733.559",
            "m1": "-515.685",
            "m2": "1890.779",
            "m3": "-90.156",
            "m4": "71.699",
            "m5": "-95.632",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
    # ## 125:141
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "731.037",
            "m1": "438.522",
            "m2": "1869.068",
            "m3": "89.976",
            "m4": "75.437",
            "m5": "102.766",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "3",
    },
]

# Advanced Cross (crossnew) — teach pendant "#110:122 ADVNCD CRSS SRT" …
# Line3D (10). Speed 100%. Smooth None.
cross_new = [
    # ## 111:126
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "732.832",
            "m1": "-515.097",
            "m2": "1891.368",
            "m3": "0.019",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "100.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": None,
    },
    # ## 112:125
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.679",
            "m1": "502.844",
            "m2": "1324.330",
            "m3": "90.010",
            "m4": "76.220",
            "m5": "90.001",
        },
        "speed": "100.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": None,
    },
    # ## 113:127
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.690",
            "m1": "502.886",
            "m2": "1324.360",
            "m3": "-89.934",
            "m4": "88.822",
            "m5": "-89.938",
        },
        "speed": "100.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": None,
    },
    # ## 114:128
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.817",
            "m1": "503.153",
            "m2": "1910.596",
            "m3": "-154.555",
            "m4": "87.256",
            "m5": "-168.493",
        },
        "speed": "100.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": None,
    },
    # ## 115:129
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.771",
            "m1": "-475.035",
            "m2": "1324.268",
            "m3": "-18.868",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "100.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": None,
    },
]

# Straight + Curve — teach pendant "##97:103 s + C START" … "##101:108 s + C END"
# Free Path (4) + LINE (10) + CURVE (17). Pendant tags as ## comments. Speed 50%.
# Starts and ends with top max around the pendant s + C sequence.
straight_curve = (
    top
    + [
        # ## 97:103 s + C START
        # ## 98:105 Free Path
        {
            "oneshot": "1",
            "emptyList": "1",
            "action": "4",
            "params": {
                "m0": "-58.632",
                "m1": "13.129",
                "m2": "8.095",
                "m3": "77.552",
                "m4": "-60.970",
                "m5": "-65.557",
            },
            "speed": "50.0",
            "delay": "0.0",
            "tool": "0",
            "coord": "0",
            "smooth": "3",
        },
        # ## 99:106 Line3D-Pose — then Curve append (emptyList 0). oneshot 1 = run once.
        {
            "oneshot": "1",
            "emptyList": "1",
            "action": "10",
            "params": {
                "m0": "548.905",
                "m1": "11.262",
                "m2": "1597.351",
                "m3": "0.002",
                "m4": "90.000",
                "m5": "0.000",
            },
            "speed": "50.0",
            "delay": "1",
            "tool": "0",
            "coord": "0",
            "smooth": None,
        },
        # ## 100:107 Curve3D-Pose (via → end)
        {
            "oneshot": "1",
            "emptyList": "0",
            "action": "17",
            "params": {
                "m0": "548.915",
                "m1": "384.181",
                "m2": "1353.735",
                "m3": "-0.001",
                "m4": "90.000",
                "m5": "0.000",
                "m0_p": "548.962",
                "m1_p": "645.186",
                "m2_p": "1597.333",
                "m3_p": "-0.009",
                "m4_p": "90.000",
                "m5_p": "0.000",
            },
            "speed": "50.0",
            "delay": "0.5",
            "tool": "0",
            "coord": "0",
            "smooth": None,
        },
        # ## 101:108 s + C END
    ]
    + top
)

# D+E — teach pendant "#102:113 D+E START" … "#109:121 D+E END"
# Line3D (10). Speed 100%. Smooth None. Ends with top max.
# Leading top removed — Cross (and other top finishes) already leave the arm there.
d_plus_e = [
    # ## 104:169
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.779",
            "m1": "0.775",
            "m2": "1428.995",
            "m3": "0.003",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "100.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": None,
    },
    # ## 105:170
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.822",
            "m1": "-565.194",
            "m2": "1651.144",
            "m3": "0.006",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "100.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": None,
    },
    # ## 106:118
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.781",
            "m1": "0.771",
            "m2": "1428.992",
            "m3": "0.004",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "100.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": None,
    },
    # ## 107:171
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.894",
            "m1": "681.043",
            "m2": "1651.037",
            "m3": "0.004",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "100.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": None,
    },
    # ## 108:172
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "548.796",
            "m1": "0.772",
            "m2": "1429.000",
            "m3": "0.001",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "100.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": None,
    },
    # ## 109:121 D+E END
] + top
# Show ends at Free Home after D+E (also when D+E is run alone).
d_plus_e = _with_speed(d_plus_e, "80.0") + copy.deepcopy(free_home)

# Bottom Curve 3D — teach pendant "#52:53 bottom curve 3d start" … "#55:56 bottom curve end"
# LINE (10) + CURVE (17). Pendant tags as ## comments. Speed 50%.
bottom_curve = [
    # ## 52:53 bottom curve 3d start
    # ## 53:55 Line3D-Pose — then Curve append. oneshot 1 = run once (0 = loop forever).
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "10",
        "params": {
            "m0": "732.938",
            "m1": "-515.155",
            "m2": "1778.089",
            "m3": "0.013",
            "m4": "90.000",
            "m5": "0.000",
        },
        "speed": "50.0",
        "delay": "0.5",
        "tool": "0",
        "coord": "0",
        "smooth": None,
    },
    # ## 54:54 Curve3D-Pose (via → end)
    {
        "oneshot": "1",
        "emptyList": "0",
        "action": "17",
        "params": {
            "m0": "733.134",
            "m1": "-73.084",
            "m2": "1349.279",
            "m3": "-179.934",
            "m4": "87.239",
            "m5": "-179.907",
            "m0_p": "548.883",
            "m1_p": "477.283",
            "m2_p": "1779.901",
            "m3_p": "0.000",
            "m4_p": "90.000",
            "m5_p": "0.000",
        },
        "speed": "50.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": None,
    },
    # ## 55:56 bottom curve end
]

# Start Animation — teach pendant "##134:159 Start" … "##141:166" (parts 1+2)
# LINE (10) + CURVE (17) + Free Path (4). Pendant tags as ## comments. Speed 50%.
start_anim = [
    # ## 134:159 Line3D-Pose
    # ## 135:161 Line3D-Pose — curve start. oneshot 1 = run once (0 = loop forever on Borunte).
    # {
    #     "oneshot": "1",
    #     "emptyList": "0",
    #     "action": "10",
    #     "params": {
    #         "m0": "548.996",
    #         "m1": "-591.115",
    #         "m2": "1694.290",
    #         "m3": "0.014",
    #         "m4": "90.000",
    #         "m5": "0.000",
    #     },
    #     "speed": "30.0",
    #     "delay": "0.5",
    #     "tool": "0",
    #     "coord": "0",
    #     "smooth": None,
    # },
    # ## 136:160 Curve3D-Pose (via → end)
    # {
    #     "oneshot": "1",
    #     "emptyList": "0",
    #     "action": "17",
    #     "params": {
    #         "m0": "548.654",
    #         "m1": "0.764",
    #         "m2": "1070.762",
    #         "m3": "0.014",
    #         "m4": "90.000",
    #         "m5": "0.000",
    #         "m0_p": "548.893",
    #         "m1_p": "477.279",
    #         "m2_p": "1692.796",
    #         "m3_p": "0.019",
    #         "m4_p": "90.000",
    #         "m5_p": "0.000",
    #     },
    #     "speed": "30.0",
    #     "delay": "0.0",
    #     "tool": "0",
    #     "coord": "0",
    #     "smooth": None,
    # },
    # ## 137:167 Free Path — append after curve so emptyList=1 cannot wipe it early
    {
        "oneshot": "1",
        "emptyList": "0",
        "action": "4",
        "params": {
            "m0": "0.004",
            "m1": "32.398",
            "m2": "3.993",
            "m3": "-0.013",
            "m4": "-36.391",
            "m5": "0.014",
        },
        "speed": "60.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": None,
        "after_udp": "h",
    },
    # ## 138:163 Free Path — send Arduino "h" when this step completes
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "4",
        "params": {
            "m0": "0.006",
            "m1": "32.396",
            "m2": "3.995",
            "m3": "-0.021",
            "m4": "-36.389",
            "m5": "-17.171",
        },
        "speed": "60.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "9",
    },
    # ## 139:164 Free Path
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "4",
        "params": {
            "m0": "0.006",
            "m1": "32.394",
            "m2": "3.996",
            "m3": "-0.023",
            "m4": "-36.391",
            "m5": "13.671",
        },
        "speed": "60.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "9",
    },
    # ## 140:165 Free Path
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "4",
        "params": {
            "m0": "0.006",
            "m1": "32.393",
            "m2": "3.996",
            "m3": "-0.021",
            "m4": "-36.384",
            "m5": "-23.364",
        },
        "speed": "60.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "9",
    },
    # ## 141:166 Free Path
    {
        "oneshot": "1",
        "emptyList": "1",
        "action": "4",
        "params": {
            "m0": "0.003",
            "m1": "32.396",
            "m2": "3.988",
            "m3": "-0.026",
            "m4": "-36.384",
            "m5": "0.019",
        },
        "speed": "60.0",
        "delay": "0.0",
        "tool": "0",
        "coord": "0",
        "smooth": "9",
    },
]


def pprint(*args, **kwargs):
    """Pretty print with timestamp"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] {' '.join(map(str, args))}")


def send_robot_command(ip, command):
    """Send command to Borunte robot - WITH BETTER ERROR HANDLING"""
    try:
        # Create socket with timeout
        sock = socket.create_connection((ip, ROBOT_PORT), timeout=10)

        # Send command
        command_json = json.dumps(command)
        pprint(f"Sending to {ip}: {command_json}")
        sock.sendall(command_json.encode("utf-8"))

        # Receive response
        response_data = sock.recv(4096)
        sock.close()

        if response_data:
            response = response_data.decode("utf-8")
            pprint(f"Response from {ip}: {response}")
            return response
        return "OK"

    except socket.timeout:
        pprint(f"TIMEOUT: Robot {ip} not responding")
        return "ERROR: Timeout"
    except ConnectionRefusedError:
        pprint(f"CONNECTION REFUSED: Robot {ip} not reachable")
        return "ERROR: Connection refused"
    except Exception as e:
        pprint(f"ERROR sending to {ip}: {e}")
        return f"ERROR: {e}"


def get_robot_status():
    """Query robot status"""
    try:
        query_command = {
            "dsID": "www.hc-system.com.RemoteMonitor",
            "reqType": "query",
            "packID": "status_query",
            "queryAddr": ["isMoving", "curMode", "curAlarm"],
        }
        response = send_robot_command(ROBOT1_IP, query_command)
        return response
    except Exception as e:
        pprint(f"Status query error: {e}")
        return None


def get_robot_pose():
    """Return the current world pose as (X, Y, Z, U, V, W)."""
    query_command = {
        "dsID": "www.hc-system.com.RemoteMonitor",
        "reqType": "query",
        "packID": "pose_query",
        "queryAddr": [
            "world-0",
            "world-1",
            "world-2",
            "world-3",
            "world-4",
            "world-5",
        ],
    }
    response = send_robot_command(ROBOT1_IP, query_command)
    if not response or str(response).startswith("ERROR"):
        raise RuntimeError(f"robot did not return a pose: {response}")

    try:
        payload = json.loads(response)
        query_data = payload["queryData"]
        if not isinstance(query_data, list) or len(query_data) < 6:
            raise ValueError("queryData does not contain six values")
        pose = tuple(float(value) for value in query_data[:6])
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"unexpected pose reply: {response!r}") from exc

    if not all(math.isfinite(value) for value in pose):
        raise ValueError(f"pose contains a non-finite value: {pose!r}")

    pprint(
        "POSE parsed:",
        " ".join(f"{axis}={value:.3f}" for axis, value in zip("XYZUVW", pose)),
    )
    return pose


# Emergency flag for interrupting movement
emergency_event = threading.Event()


def _parse_is_moving(status):
    """Return True/False/None from a status query response."""
    if not status or status == "ERROR: Timeout" or str(status).startswith("ERROR"):
        return None
    try:
        if status.startswith("{"):
            status_data = json.loads(status)
            if "queryData" in status_data and len(status_data["queryData"]) >= 1:
                is_moving = status_data["queryData"][0]
                return is_moving == "1" or is_moving == 1
    except (json.JSONDecodeError, TypeError, IndexError):
        pass
    return None


def wait_for_robot_completion(
    pattern_name,
    timeout=120,
    start_grace=1.5,
    require_motion=False,
    idle_hold=0.8,
):
    """
    Wait until the robot reports not moving (or interrupt / timeout).

    require_motion=True: do not succeed until isMoving has been seen True at
    least once (or motion_start_window elapses → fail).

    idle_hold: isMoving must stay False continuously for this many seconds
    before we treat the step as done. Critical for Line3D+Curve3D chains:
    Borunte often reports idle during a pose's `delay` (and briefly between
    queued instructions). If we advance early, the next emptyList=1 AddRCC
    wipes the still-queued Curve3D — looks exactly like "curve skipped".
    """
    pprint(
        f"--- Waiting for {pattern_name} to complete "
        f"(idle_hold={idle_hold:.1f}s) ---"
    )
    start_time = time.time()
    saw_moving = False
    idle_since = None

    grace_deadline = start_time + start_grace
    while time.time() < grace_deadline:
        if emergency_event.is_set():
            pprint(f"--- {pattern_name} INTERRUPTED BY EMERGENCY ---")
            return False
        moving = _parse_is_moving(get_robot_status())
        if moving is True:
            saw_moving = True
            idle_since = None
            pprint(f"Robot status: isMoving=1 ({pattern_name})")
            break
        time.sleep(0.1)

    motion_start_window = max(start_grace, 3.0) if require_motion else start_grace

    while time.time() - start_time < timeout:
        if emergency_event.is_set():
            pprint(f"--- {pattern_name} INTERRUPTED BY EMERGENCY ---")
            return False
        moving = _parse_is_moving(get_robot_status())
        if moving is True:
            if not saw_moving:
                pprint(f"Robot status: isMoving=1 ({pattern_name})")
            saw_moving = True
            idle_since = None
        elif moving is False:
            if require_motion and not saw_moving:
                if time.time() - start_time < motion_start_window:
                    time.sleep(0.15)
                    continue
                pprint(
                    f"--- {pattern_name} NEVER STARTED (isMoving stayed 0 — "
                    "curve/line may have been skipped) ---"
                )
                return False
            now = time.time()
            if idle_since is None:
                idle_since = now
                pprint(
                    f"Robot status: isMoving=0 ({pattern_name}) — "
                    f"holding {idle_hold:.1f}s to confirm idle"
                )
            elif now - idle_since >= idle_hold:
                pprint(f"--- {pattern_name} COMPLETED ---")
                return True
        else:
            # Unknown status — do not count toward idle_hold
            idle_since = None
        time.sleep(0.2)

    pprint(f"--- {pattern_name} timeout or error ---")
    return False


def robot1_clear_remote_list(pack_id="clear_queue"):
    """Wipe Borunte remote instruction list (emptyList=1, no instructions)."""
    command_clear = {
        "dsID": "www.hc-system.com.HCRemoteCommand",
        "reqType": "AddRCC",
        "emptyList": "1",
        "packID": pack_id,
        "instructions": [],
    }
    return send_robot_command(ROBOT1_IP, command_clear)


def robot1_action_stop(pack_id="action_stop"):
    command_stop = {
        "dsID": "www.hc-system.com.RemoteMonitor",
        "reqType": "command",
        "packID": pack_id,
        "cmdData": ["actionStop"],
    }
    return send_robot_command(ROBOT1_IP, command_stop)


def robot1_flush_motion(reason="flush", wait_idle=True):
    """
    Hard stop + clear remote queue. Call on Stop, before Release, and on server boot.
    Clearing twice covers a late AddRCC that raced the first clear.
    """
    pprint(f"--- Flush motion ({reason}) ---")
    r1 = robot1_action_stop(f"stop_{reason}")
    time.sleep(0.3)
    r2 = robot1_clear_remote_list(f"clear1_{reason}")
    time.sleep(0.3)
    r3 = robot1_clear_remote_list(f"clear2_{reason}")
    if wait_idle:
        # Best-effort: do not block forever if status query fails
        deadline = time.time() + 8
        while time.time() < deadline:
            if emergency_event.is_set() and reason not in ("boot", "release"):
                break
            moving = _parse_is_moving(get_robot_status())
            if moving is False:
                break
            time.sleep(0.4)
    return r1, r2, r3


def _instruction_from_step(step):
    """Build one Borunte AddRCC instruction dict from a pattern step."""
    instr = {
        "oneshot": step["oneshot"],
        "action": step["action"],
        "ckStatus": "0x3F",
        "speed": step["speed"],
        "delay": step["delay"],
        "tool": step["tool"],
        "coord": step["coord"],
    }
    instr.update(step["params"])
    if step["smooth"] is not None:
        instr["smooth"] = step["smooth"]
    return instr


def execute_robot1(pattern, pattern_name="Pattern"):
    """
    Execute robot pattern using the same AddRCC rules as
    Borunte_6Aixs_robot/Latest_fullspeed_sync.py:

    - Use each step's emptyList (do NOT always clear).
    - emptyList=0 means APPEND to the remote queue — send those steps
      immediately after the previous AddRCC, without waiting for idle.
    - Wait for isMoving=0 only after a chain finishes (next emptyList=1
      or end of pattern).

    That is what makes Line3D → Curve3D work: the curve must be queued
    while the line is still in the list (oneshot 0 + emptyList 0).
    """
    pprint(f"--- Starting {pattern_name} ---")

    idx = 0
    while idx < len(pattern):
        if emergency_event.is_set():
            pprint(f"--- {pattern_name} INTERRUPTED BY EMERGENCY ---")
            return False

        # Build a queue chain: this step + any following emptyList=0 appends
        chain = [idx]
        j = idx + 1
        while j < len(pattern) and str(pattern[j].get("emptyList", "1")) == "0":
            chain.append(j)
            j += 1

        if len(chain) > 1:
            pprint(
                f"--- Steps {chain[0] + 1}-{chain[-1] + 1}/{len(pattern)} "
                f"queued chain (emptyList append) ---"
            )
        else:
            pprint(f"--- Step {idx + 1}/{len(pattern)} ---")

        has_curve = False
        max_step_delay = 0.0
        for step_i in chain:
            step = pattern[step_i]
            if str(step.get("action")) == "17":
                has_curve = True
            try:
                max_step_delay = max(max_step_delay, float(step.get("delay") or 0))
            except (TypeError, ValueError):
                pass

        # Same send style as Latest_fullspeed_sync.py: one instruction per AddRCC,
        # honor emptyList (0 = append). Do NOT wait between appends.
        # Note: oneshot 1 = run once; oneshot 0 = keep/re-run (loop) per Borunte docs.
        for bi, step_i in enumerate(chain):
            if emergency_event.is_set():
                pprint(f"--- {pattern_name} INTERRUPTED BY EMERGENCY ---")
                return False

            step = pattern[step_i]
            empty_list = str(step.get("emptyList", "1"))
            if step_i == 0 and bi == 0:
                empty_list = "1"

            command = {
                "dsID": "www.hc-system.com.HCRemoteCommand",
                "reqType": "AddRCC",
                "emptyList": empty_list,
                "packID": str(step_i),
                "instructions": [_instruction_from_step(step)],
            }
            pprint(
                f"  AddRCC step {step_i + 1}: action={step.get('action')} "
                f"oneshot={step.get('oneshot')} emptyList={empty_list}"
            )
            response = send_robot_command(ROBOT1_IP, command)
            pprint(f"  AddRCC reply: {response!r}")
            if "ERROR" in str(response):
                pprint(f"FAILED: {pattern_name} at step {step_i + 1}")
                return False

            # Reference uses time.sleep(1) between every AddRCC
            if bi < len(chain) - 1:
                time.sleep(1.0)

        if len(chain) == 1:
            step_name = f"{pattern_name} step {idx + 1}/{len(pattern)}"
        else:
            step_name = (
                f"{pattern_name} steps {chain[0] + 1}-{chain[-1] + 1}/{len(pattern)}"
            )

        # Hold idle longer than pose delays so Free Path emptyList=1 cannot
        # wipe a Curve still sitting in the remote list.
        idle_hold = 0.8
        if has_curve or len(chain) > 1:
            idle_hold = max(2.0, max_step_delay + 1.5)

        if not wait_for_robot_completion(
            step_name,
            timeout=180,
            start_grace=2.5 if has_curve or len(chain) > 1 else 1.5,
            require_motion=has_curve,
            idle_hold=idle_hold,
        ):
            return False

        for step_i in chain:
            after_udp = pattern[step_i].get("after_udp")
            if after_udp:
                score_udp_send_notify(str(after_udp).lower())

        idx = chain[-1] + 1

    return True


def robot1_emergency():
    """Emergency stop — halt and wipe remote queue."""
    pprint("EMERGENCY STOP")
    emergency_event.set()
    r1, r2, r3 = robot1_flush_motion("emergency", wait_idle=True)

    command_emergency = {
        "dsID": "www.hc-system.com.RemoteMonitor",
        "reqType": "command",
        "packID": "emergency_button",
        "cmdData": ["stopButton"],
    }
    response4 = send_robot_command(ROBOT1_IP, command_emergency)
    return r1, r2, r3, response4


def robot1_stop():
    """Regular stop — interrupt wait loops and wipe remote queue."""
    pprint("--- STOP command ---")
    emergency_event.set()
    return robot1_flush_motion("stop", wait_idle=True)


def robot1_clear_alarm(pack_id="clear_alarm"):
    """
    Clear controller alarm. This firmware rejects bare clearAlarm
    ('Wrong cmdData size'), so use clearAlarmRunNext only AFTER the remote
    list has already been wiped — then 'run next' has nothing to execute.
    """
    command = {
        "dsID": "www.hc-system.com.RemoteMonitor",
        "reqType": "command",
        "packID": pack_id,
        "cmdData": ["clearAlarmRunNext"],
    }
    return send_robot_command(ROBOT1_IP, command)


def robot1_release_emergency():
    """
    Release emergency without running leftover instructions.
    Flush the remote list first, then clear alarm + startButton.
    """
    pprint("--- Releasing emergency (queue cleared first) ---")
    robot1_flush_motion("release", wait_idle=True)

    response1 = robot1_clear_alarm("clear_alarm")
    time.sleep(0.5)

    # Wipe again in case anything was revived
    robot1_clear_remote_list("clear_after_alarm")
    time.sleep(0.3)

    command_start = {
        "dsID": "www.hc-system.com.RemoteMonitor",
        "reqType": "command",
        "packID": "release_emergency",
        "cmdData": ["startButton"],
    }
    response2 = send_robot_command(ROBOT1_IP, command_start)

    # Queue must stay empty after enable
    robot1_clear_remote_list("clear_after_start")
    emergency_event.clear()
    return response1, response2


def robot1_sanitize_on_boot():
    """
    Call when this Python process starts. The robot controller keeps its remote
    list even if our server crashed mid-pattern — flush it so the next command
    cannot resume a leftover path.
    """
    global require_home_after_release
    pprint("=== Boot sanitize: stop robot + clear remote queue ===")
    emergency_event.clear()
    robot1_flush_motion("boot", wait_idle=True)

    robot1_clear_alarm("boot_clear_alarm")
    time.sleep(0.3)
    robot1_clear_remote_list("boot_clear_after_alarm")

    # Enable controller with an empty queue (stay still).
    command_start = {
        "dsID": "www.hc-system.com.RemoteMonitor",
        "reqType": "command",
        "packID": "boot_start",
        "cmdData": ["startButton"],
    }
    send_robot_command(ROBOT1_IP, command_start)
    robot1_clear_remote_list("boot_clear_after_start")

    # Force a manual Home before show patterns after a (re)start.
    require_home_after_release = True
    pprint("=== Boot sanitize done — send Home (h) before other patterns ===")


PATTERNS = {
    "h": (Home, "HOME"),
    "freehome": (free_home, "FREE_HOME"),
    "risedip": (rise_dip, "RISE_DIP"),
    "sway": (sway, "SWAY"),
    "cross": (cross, "CROSS"),
    "crossnew": (cross_new, "CROSS_NEW"),
    "triangle": (triangle, "TRIANGLE"),
    "toptilt": (top_tilt, "TOP_TILT"),
    "fronttilt": (front_tilt, "FRONT_TILT"),
    "crownstart": (crown_start, "CROWN_START"),
    "starstart": (star_start, "STAR_START"),
    "straightcurve": (straight_curve, "STRAIGHT_CURVE"),
    "dpluse": (d_plus_e, "D_PLUS_E"),
    "bottomcurve": (bottom_curve, "BOTTOM_CURVE"),
    "startanim": (start_anim, "START_ANIM"),
    # Individual poses
    "center": (center, "CENTER"),
    "bleft": (bleft, "B_LEFT"),
    "bright": (bright, "B_RIGHT"),
    "top": (top, "TOP"),
    "bottom": (bottom, "BOTTOM"),
    "leftmax": (leftmax, "LEFT_MAX"),
    "rightmax": (rightmax, "RIGHT_MAX"),
    "topleft": (topleft, "TOP_LEFT"),
    "topright": (topright, "TOP_RIGHT"),
    "swayctr": (swayctr, "SWAY_CTR"),
    "mid": (mid, "MID"),
}
CONTROL_COMMANDS = (
    "stop",
    "softstop",
    "scorestart",
    "scorereset",
    "scorep",
    "scoreh",
    "e",
    "r",
    "status",
    "querypose",
    "quit",
    "testall",
    "testpattern",
)
# Longest first so "softstop" wins over "stop", "scorereset" over shorter cmds
KNOWN_COMMANDS = tuple(
    sorted(list(PATTERNS.keys()) + list(CONTROL_COMMANDS), key=len, reverse=True)
)
HELP_TEXT = (
    "Available commands: h, freehome, risedip, sway, cross, crossnew, triangle, "
    "toptilt, fronttilt, crownstart, starstart, straightcurve, dpluse, bottomcurve, "
    "startanim, center, bleft, bright, top, bottom, "
    "leftmax, rightmax, topleft, topright, swayctr, mid, testall, testpattern, softstop, "
    "scorep, scoreh, scorestart, scorereset, scorebright:0-255, stop, e, r, status, querypose, quit"
)


def normalize_command(message):
    """Normalize WS/TCP payloads (str or bytes) to a lowercase command string."""
    if isinstance(message, (bytes, bytearray)):
        message = message.decode("utf-8", errors="ignore")
    cmd = str(message).strip().lower()
    # Unity may send \0 padding or \r\n
    cmd = cmd.replace("\x00", "").strip()
    return cmd


def extract_tcp_commands(buffer):
    """
    Pull known commands from a TCP stream buffer.
    Handles: missing newlines, hello+command glued together, and "p1p1" batches.
    Returns (commands, remaining_buffer).
    """
    buffer = buffer.replace("\x00", "").lower()
    commands = []

    while buffer:
        # Drop whitespace / separators
        if buffer[0] in " \t\r\n":
            buffer = buffer[1:]
            continue

        # Strip Unity hello marker (may be glued to a real command)
        if buffer.startswith("----"):
            end = buffer.find("----", 4)
            if end == -1:
                # Incomplete hello — wait for more bytes
                break
            buffer = buffer[end + 4 :]
            continue
        if buffer.startswith("hello from unity"):
            buffer = buffer[len("hello from unity") :]
            continue

        matched = None
        for cmd in KNOWN_COMMANDS:
            if buffer.startswith(cmd):
                matched = cmd
                break

        if matched:
            commands.append(matched)
            buffer = buffer[len(matched) :]
            continue

        # Incomplete prefix of a known command (e.g. only "p" so far) — wait
        if any(cmd.startswith(buffer) for cmd in KNOWN_COMMANDS):
            break

        # Unknown junk — drop one character and keep scanning
        buffer = buffer[1:]

    return commands, buffer


async def send_tcp(writer, reply):
    """Send one line to a single Unity TCP client."""
    try:
        writer.write((reply + "\n").encode("utf-8"))
        await writer.drain()
    except Exception as e:
        pprint(f"TCP send failed: {e}")
        tcp_clients.discard(writer)


async def broadcast_tcp(reply):
    """Send an event line to every connected Unity TCP client."""
    if not tcp_clients:
        return
    pprint(f"Broadcast TCP -> Unity: {reply}")
    dead = []
    for writer in list(tcp_clients):
        try:
            writer.write((reply + "\n").encode("utf-8"))
            await writer.drain()
        except Exception as e:
            pprint(f"TCP broadcast failed: {e}")
            dead.append(writer)
    for writer in dead:
        tcp_clients.discard(writer)


async def broadcast_ws(reply):
    """Send an event to every connected HTML WebSocket client."""
    if not connected_clients:
        return
    pprint(f"Broadcast WS -> HTML: {reply}")
    dead = []
    for ws in list(connected_clients):
        try:
            await ws.send(reply)
        except Exception as e:
            pprint(f"WebSocket broadcast failed: {e}")
            dead.append(ws)
    for ws in dead:
        connected_clients.discard(ws)


async def broadcast_all(reply):
    """Notify HTML + Unity clients of a shared event (e.g. scoreboard)."""
    await broadcast_ws(reply)
    await broadcast_tcp(reply)


def score_udp_send(payload):
    """Send one UDP datagram to the Arduino scoreboard. Returns True on send."""
    global _score_udp_sock
    if _score_udp_sock is None:
        pprint("SCORE UDP: socket not ready")
        return False
    data = payload.encode("ascii") if isinstance(payload, str) else payload
    try:
        _score_udp_sock.sendto(data, (SCORE_ARDUINO_IP, SCORE_ARDUINO_PORT))
        pprint(f"SCORE UDP → {SCORE_ARDUINO_IP}:{SCORE_ARDUINO_PORT} {payload!r}")
        return True
    except Exception as e:
        pprint(f"SCORE UDP send failed: {e}")
        return False


def _score_notify_clients(message):
    """Broadcast a scoreboard event to all WS/TCP clients from any thread."""
    global _main_loop
    loop = _main_loop
    if loop is None:
        return
    try:
        asyncio.run_coroutine_threadsafe(broadcast_all(message), loop)
    except Exception as e:
        pprint(f"SCORE notify failed: {e}")


def score_udp_send_notify(payload):
    """Send UDP to Arduino and broadcast ARDUINO TX events to consoles."""
    text = str(payload).strip()
    # Keep B:value case; single-letter scoreboard cmds stay lowercase.
    if ":" not in text:
        text = text.lower()
    ok = score_udp_send(text)
    if ok:
        _score_notify_clients(f"ARDUINO TX: {text}")
        lowered = text.lower()
        if lowered == "p":
            _score_notify_clients("SCORE_P SENT")
        elif lowered == "h":
            _score_notify_clients("SCORE_H SENT")
        elif lowered == "s":
            _score_notify_clients("SCORE_START SENT")
        elif lowered == "r":
            _score_notify_clients("SCORE_RESET SENT")
        elif lowered.startswith("b:"):
            _score_notify_clients(f"SCORE_BRIGHT SENT: {text.split(':', 1)[1].strip()}")
    else:
        _score_notify_clients(f"ARDUINO TX FAILED: {text}")
    return ok


def _score_udp_on_datagram(data, addr):
    """Thread/callback path when Arduino sends a UDP packet."""
    try:
        text = data.decode("utf-8", errors="ignore").strip()
    except Exception:
        text = ""
    pprint(f"SCORE UDP ← {addr}: {text!r}")
    if not text:
        return

    # Always replay raw Arduino traffic to consoles / game.
    _score_notify_clients(f"ARDUINO RX: {text}")

    lowered = text.lower()
    if lowered.startswith("s:"):
        value = text.split(":", 1)[1].strip()
        if value:
            _score_notify_clients(f"SCORE: {value}")
    elif lowered.startswith("b:"):
        value = text.split(":", 1)[1].strip()
        if value:
            _score_notify_clients(f"BRIGHTNESS: {value}")
    elif lowered in ("p", "h", "s", "r"):
        _score_notify_clients(f"ARDUINO ACK: {lowered}")


def _score_udp_recv_loop(sock):
    """Blocking UDP receive loop (runs in a daemon thread)."""
    while True:
        try:
            data, addr = sock.recvfrom(256)
        except OSError:
            break
        except Exception as e:
            pprint(f"SCORE UDP recv error: {e}")
            continue
        try:
            _score_udp_on_datagram(data, addr)
        except Exception as e:
            pprint(f"SCORE UDP handle error: {e}")


def start_score_udp():
    """Bind PC listen port 8889 and start Arduino scoreboard UDP I/O."""
    global _score_udp_sock
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind((SCORE_LISTEN_HOST, SCORE_LISTEN_PORT))
    except OSError as e:
        sock.close()
        pprint(
            f"FATAL: UDP scoreboard port {SCORE_LISTEN_PORT} already in use. "
            "Close SocketTest (or whatever is bound to 8889), then restart."
        )
        pprint(f"  {e}")
        raise SystemExit(1) from e
    _score_udp_sock = sock
    t = threading.Thread(
        target=_score_udp_recv_loop, args=(sock,), daemon=True, name="score-udp"
    )
    t.start()
    pprint(
        f"Scoreboard UDP listening on {SCORE_LISTEN_HOST}:{SCORE_LISTEN_PORT} "
        f"(Arduino {SCORE_ARDUINO_IP}:{SCORE_ARDUINO_PORT})"
    )
    return sock


async def send_reply(reply, websocket=None, writer=None, to_unity=False):
    """Reply to a WebSocket client and/or Unity TCP client(s)."""
    if websocket is not None:
        try:
            await websocket.send(reply)
        except Exception as e:
            pprint(f"WebSocket send failed: {e}")
    if to_unity:
        await broadcast_tcp(reply)
    elif writer is not None:
        await send_tcp(writer, reply)


async def execute_pattern_with_notification(
    pattern, pattern_name, websocket=None, writer=None
):
    """Run a pattern in a worker thread and notify clients (always notify Unity)."""
    await send_reply(f"{pattern_name} started.", websocket, writer, to_unity=True)
    await broadcast_ws(f"{pattern_name} started.")
    loop = asyncio.get_running_loop()
    try:
        success = await loop.run_in_executor(
            None, execute_robot1, pattern, pattern_name
        )
        event = (
            f"{pattern_name} COMPLETED"
            if success
            else f"{pattern_name} FAILED OR INTERRUPTED"
        )
        await send_reply(event, websocket, writer, to_unity=True)
        # Also fan out so console sees game-driven startanim failures/success.
        await broadcast_ws(event)
        return success
    except asyncio.CancelledError:
        await send_reply(
            f"{pattern_name} FAILED OR INTERRUPTED",
            websocket,
            writer,
            to_unity=True,
        )
        await broadcast_ws(f"{pattern_name} FAILED OR INTERRUPTED")
        raise


async def execute_testall(websocket=None, writer=None):
    """
    Home → rise_dip → sway → cross → triangle → Home.
    Progress counts the 4 patterns + final Home as 1..5.
    Interruptible via stop/e (emergency_event + task cancel).
    """
    global require_home_after_release
    require_home_after_release = False
    loop = asyncio.get_running_loop()

    # Counted sequence after the initial Home (x/5)
    counted = [
        (rise_dip, "RISE_DIP"),
        (sway, "SWAY"),
        (cross, "CROSS"),
        (triangle, "TRIANGLE"),
        (Home, "HOME"),
    ]

    async def run_one(pattern, name):
        await send_reply(f"{name} started.", websocket, writer, to_unity=True)
        success = await loop.run_in_executor(None, execute_robot1, pattern, name)
        if success and not emergency_event.is_set():
            await send_reply(f"{name} COMPLETED", websocket, writer, to_unity=True)
            return True
        await send_reply(
            f"{name} FAILED OR INTERRUPTED", websocket, writer, to_unity=True
        )
        return False

    try:
        await send_reply("TESTALL started.", websocket, writer, to_unity=True)

        # Prerequisite Home (not counted in x/5)
        if emergency_event.is_set() or not await run_one(Home, "HOME"):
            await send_reply("TESTALL ABORTED", websocket, writer, to_unity=True)
            return False
        await asyncio.sleep(1.5)

        for i, (pattern, name) in enumerate(counted, start=1):
            if emergency_event.is_set():
                await send_reply("TESTALL ABORTED", websocket, writer, to_unity=True)
                return False
            if not await run_one(pattern, name):
                await send_reply("TESTALL ABORTED", websocket, writer, to_unity=True)
                return False
            await send_reply(
                f"TESTALL: {i}/5 {name} COMPLETED",
                websocket,
                writer,
                to_unity=True,
            )
            if i < len(counted):
                await asyncio.sleep(1.5)

        await send_reply("TESTALL FINISHED", websocket, writer, to_unity=True)
        return True
    except asyncio.CancelledError:
        await send_reply("TESTALL ABORTED", websocket, writer, to_unity=True)
        raise


async def execute_testpattern(websocket=None, writer=None):
    """
    Game show sequence: crown → triangle → cross → D+E (no Home first).
    Interruptible via stop/e.
    """
    global require_home_after_release
    require_home_after_release = False
    loop = asyncio.get_running_loop()

    counted = [
        (crown_start, "CROWN_START"),
        (triangle, "TRIANGLE"),
        (cross, "CROSS"),
        (d_plus_e, "D_PLUS_E"),
    ]

    async def run_one(pattern, name):
        await send_reply(f"{name} started.", websocket, writer, to_unity=True)
        success = await loop.run_in_executor(None, execute_robot1, pattern, name)
        if success and not emergency_event.is_set():
            await send_reply(f"{name} COMPLETED", websocket, writer, to_unity=True)
            return True
        await send_reply(
            f"{name} FAILED OR INTERRUPTED", websocket, writer, to_unity=True
        )
        return False

    try:
        await send_reply("TESTPATTERN started.", websocket, writer, to_unity=True)

        total = len(counted)
        for i, (pattern, name) in enumerate(counted, start=1):
            if emergency_event.is_set():
                await send_reply("TESTPATTERN ABORTED", websocket, writer, to_unity=True)
                return False
            if not await run_one(pattern, name):
                await send_reply("TESTPATTERN ABORTED", websocket, writer, to_unity=True)
                return False
            await send_reply(
                f"TESTPATTERN: {i}/{total} {name} COMPLETED",
                websocket,
                writer,
                to_unity=True,
            )
            if i < total:
                await asyncio.sleep(1.5)

        await send_reply("TESTPATTERN FINISHED", websocket, writer, to_unity=True)
        return True
    except asyncio.CancelledError:
        await send_reply("TESTPATTERN ABORTED", websocket, writer, to_unity=True)
        raise


async def execute_softstop(websocket=None, writer=None):
    """
    After halt: re-enable controller (startButton) then ALWAYS run Free Home.
    actionStop leaves the arm halted; without startButton, Free Home never runs.
    Falls back to cartesian Home if Free Home fails.
    """
    global require_home_after_release
    loop = asyncio.get_running_loop()
    try:
        require_home_after_release = False
        emergency_event.clear()

        # Re-enable motion after actionStop (no alarm clear / no Release needed)
        def _reenable():
            pprint("=== SOFTSTOP: startButton (re-enable after halt) ===")
            command_start = {
                "dsID": "www.hc-system.com.RemoteMonitor",
                "reqType": "command",
                "packID": "softstop_start",
                "cmdData": ["startButton"],
            }
            send_robot_command(ROBOT1_IP, command_start)
            time.sleep(0.4)
            robot1_clear_remote_list("softstop_clear")

        await loop.run_in_executor(None, _reenable)

        # ALWAYS call Free Home after a game/timer soft stop
        pprint("=== SOFTSTOP: calling FREE_HOME now ===")
        await send_reply("FREE_HOME started.", websocket, writer, to_unity=True)
        success = await loop.run_in_executor(
            None, execute_robot1, free_home, "FREE_HOME"
        )
        if success and not emergency_event.is_set():
            pprint("=== SOFTSTOP: FREE_HOME COMPLETED ===")
            await send_reply("FREE_HOME COMPLETED", websocket, writer, to_unity=True)
            await send_reply("SOFTSTOP COMPLETED", websocket, writer, to_unity=True)
            return True

        pprint("=== SOFTSTOP: FREE_HOME failed — falling back to HOME ===")
        await send_reply(
            "FREE_HOME FAILED OR INTERRUPTED", websocket, writer, to_unity=True
        )
        await send_reply("HOME started.", websocket, writer, to_unity=True)
        success = await loop.run_in_executor(None, execute_robot1, Home, "HOME")
        if success and not emergency_event.is_set():
            await send_reply("HOME COMPLETED", websocket, writer, to_unity=True)
            await send_reply("SOFTSTOP COMPLETED", websocket, writer, to_unity=True)
            return True

        await send_reply("HOME FAILED OR INTERRUPTED", websocket, writer, to_unity=True)
        await send_reply("SOFTSTOP ABORTED", websocket, writer, to_unity=True)
        return False
    except asyncio.CancelledError:
        await send_reply("SOFTSTOP ABORTED", websocket, writer, to_unity=True)
        raise


async def handle_command(cmd, websocket=None, writer=None):
    """
    Shared command handler for HTML (WebSocket) and Unity (raw TCP).
    Returns False if the client should disconnect (quit).
    """
    global movement_task, require_home_after_release
    cmd = normalize_command(cmd)
    pprint(f"Parsed command: {cmd!r}")

    # Unity handshake / noise — ignore quietly
    if not cmd or cmd.startswith("----") or "hello from unity" in cmd:
        pprint(f"Ignoring non-command payload: {cmd!r}")
        return True

    loop = asyncio.get_running_loop()

    async def cancel_movement_task():
        if movement_task and not movement_task.done():
            movement_task.cancel()
            try:
                await movement_task
            except asyncio.CancelledError:
                pass
            except Exception:
                pass

    if cmd in PATTERNS:
        # Safer policy: while a move is running, only stop / emergency are allowed.
        # Do not retarget mid-path — that creates unplanned connectors.
        if movement_task and not movement_task.done():
            await send_reply(
                "Movement running. Only stop or emergency (e) allowed. "
                "Then Home when idle.",
                websocket,
                writer,
                to_unity=True,
            )
            return True

        # After release / stop / server restart, only Home / Free Home until you send one.
        if require_home_after_release and cmd not in ("h", "freehome"):
            await send_reply(
                "Send Home (h) or Free Home (freehome) first (after release or stop).",
                websocket,
                writer,
                to_unity=True,
            )
            return True

        emergency_event.clear()
        if cmd in ("h", "freehome"):
            require_home_after_release = False
        pattern, name = PATTERNS[cmd]
        movement_task = asyncio.create_task(
            execute_pattern_with_notification(pattern, name, websocket, writer)
        )
    elif cmd == "testall":
        # Safer policy: while a move is running, only stop / emergency are allowed.
        if movement_task and not movement_task.done():
            await send_reply(
                "Movement running. Only stop or emergency (e) allowed. "
                "Then Home when idle.",
                websocket,
                writer,
                to_unity=True,
            )
            return True
        # testall clears the home gate and homes itself first
        emergency_event.clear()
        require_home_after_release = False
        movement_task = asyncio.create_task(execute_testall(websocket, writer))
    elif cmd == "testpattern":
        if movement_task and not movement_task.done():
            await send_reply(
                "Movement running. Only stop or emergency (e) allowed. "
                "Then Home when idle.",
                websocket,
                writer,
                to_unity=True,
            )
            return True
        emergency_event.clear()
        require_home_after_release = False
        movement_task = asyncio.create_task(execute_testpattern(websocket, writer))
    elif cmd == "stop":
        # Halt + wipe remote queue. Operator recovers on console: Release → Home.
        # Do NOT auto Free Home (that is softstop only).
        emergency_event.set()
        await cancel_movement_task()
        await loop.run_in_executor(None, robot1_stop)
        emergency_event.clear()
        movement_task = None
        require_home_after_release = True
        await send_reply("STOP COMPLETED", websocket, writer, to_unity=True)
        await send_reply(
            "Send Release (r) then Home (h) when ready.",
            websocket,
            writer,
            to_unity=True,
        )
    elif cmd == "softstop":
        # One-shot booth end: halt → re-enable → ALWAYS Free Home (no Release)
        # Fire-and-forget task so Free Home continues even if the tablet navigates away
        pprint("=== SOFTSTOP command received — will halt then FREE_HOME ===")
        await send_reply("SOFTSTOP started.", websocket, writer, to_unity=True)
        emergency_event.set()
        await cancel_movement_task()
        await loop.run_in_executor(None, robot1_stop)
        emergency_event.clear()
        require_home_after_release = False
        movement_task = None
        await send_reply("STOP COMPLETED", websocket, writer, to_unity=True)
        await asyncio.sleep(0.3)
        movement_task = asyncio.create_task(execute_softstop(websocket, writer))
    elif cmd == "scorep":
        ok = await loop.run_in_executor(None, score_udp_send_notify, "p")
        await send_reply(
            "SCORE_P SENT" if ok else "SCORE_P FAILED",
            websocket,
            writer,
            to_unity=True,
        )
    elif cmd == "scoreh":
        ok = await loop.run_in_executor(None, score_udp_send_notify, "h")
        await send_reply(
            "SCORE_H SENT" if ok else "SCORE_H FAILED",
            websocket,
            writer,
            to_unity=True,
        )
    elif cmd == "scorestart":
        ok = await loop.run_in_executor(None, score_udp_send_notify, "s")
        await send_reply(
            "SCORE_START SENT" if ok else "SCORE_START FAILED",
            websocket,
            writer,
            to_unity=True,
        )
    elif cmd == "scorereset":
        ok = await loop.run_in_executor(None, score_udp_send_notify, "r")
        await send_reply(
            "SCORE_RESET SENT" if ok else "SCORE_RESET FAILED",
            websocket,
            writer,
            to_unity=True,
        )
    elif cmd.startswith("scorebright:") or cmd.startswith("scorebright "):
        raw = cmd.split(":", 1)[-1] if ":" in cmd else cmd.split(None, 1)[-1]
        raw = raw.strip()
        try:
            value = int(float(raw))
        except ValueError:
            await send_reply(
                "SCORE_BRIGHT FAILED: bad value", websocket, writer, to_unity=True
            )
            return True
        value = max(0, min(255, value))
        ok = await loop.run_in_executor(None, score_udp_send_notify, f"B:{value}")
        await send_reply(
            f"SCORE_BRIGHT SENT: {value}" if ok else "SCORE_BRIGHT FAILED",
            websocket,
            writer,
            to_unity=True,
        )
    elif cmd == "e":
        await cancel_movement_task()
        await loop.run_in_executor(None, robot1_emergency)
        await send_reply("EMERGENCY STOP ACTIVATED", websocket, writer, to_unity=True)
    elif cmd == "r":
        if movement_task and not movement_task.done():
            await send_reply(
                "Movement running. Press stop or emergency (e) before release.",
                websocket,
                writer,
                to_unity=True,
            )
            return True
        await loop.run_in_executor(None, robot1_release_emergency)
        emergency_event.clear()
        # Do not auto-home — wait for a manual Home (h) command.
        require_home_after_release = True
        await send_reply(
            "EMERGENCY RELEASED. Send Home (h) when ready.",
            websocket,
            writer,
            to_unity=True,
        )
    elif cmd == "status":
        status = await loop.run_in_executor(None, get_robot_status)
        await send_reply(f"STATUS: {status}", websocket, writer, to_unity=True)
    elif cmd == "querypose":
        try:
            pose = await loop.run_in_executor(None, get_robot_pose)
            formatted_pose = " ".join(
                f"{axis}={value:.3f}" for axis, value in zip("XYZUVW", pose)
            )
            await send_reply(
                f"POSE: {formatted_pose}",
                websocket,
                writer,
                to_unity=True,
            )
        except Exception as exc:
            pprint(f"Pose query error: {exc}")
            await send_reply(
                f"POSE QUERY FAILED: {exc}",
                websocket,
                writer,
                to_unity=True,
            )
    elif cmd == "quit":
        await send_reply("Connection closing.", websocket, writer)
        return False
    else:
        await send_reply(HELP_TEXT, websocket, writer)
    return True


async def websocket_handler(websocket):
    """Handle browser WebSocket clients (robot_tester.html)."""
    addr = websocket.remote_address
    pprint(f"WebSocket client connected: {addr}")
    connected_clients.add(websocket)

    await send_reply(f"Robot server connected. {HELP_TEXT}", websocket=websocket)

    try:
        async for message in websocket:
            pprint(f"WS received raw={message!r} from {addr}")
            keep_going = await handle_command(message, websocket=websocket)
            if not keep_going:
                break
    except websockets.exceptions.ConnectionClosed:
        pprint(f"WebSocket client disconnected: {addr}")
    except Exception as e:
        pprint(f"Error with WebSocket client {addr}: {e}")
    finally:
        connected_clients.discard(websocket)
        pprint(f"Cleaned up WebSocket connection for {addr}")


async def tcp_handler(reader, writer):
    """Handle Unity raw TCP clients (SocketClient / TcpClient)."""
    addr = writer.get_extra_info("peername")
    sock = writer.get_extra_info("socket")
    if sock is not None:
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass

    tcp_clients.add(writer)
    pprint(f"Unity TCP client connected: {addr} (clients={len(tcp_clients)})")
    await send_reply(f"Robot server connected. {HELP_TEXT}", writer=writer)

    buffer = ""
    try:
        while True:
            data = await reader.read(1024)
            if not data:
                break
            chunk = data.decode("utf-8", errors="ignore")
            pprint(f"TCP received raw={chunk!r} from {addr}")
            buffer += chunk
            commands, buffer = extract_tcp_commands(buffer)
            if not commands:
                pprint(f"TCP buffer waiting for complete command: {buffer!r}")
            for cmd in commands:
                keep_going = await handle_command(cmd, writer=writer)
                if not keep_going:
                    return
    except ConnectionResetError:
        pprint(f"Unity TCP client reset: {addr}")
    except Exception as e:
        pprint(f"Error with Unity TCP client {addr}: {e}")
    finally:
        tcp_clients.discard(writer)
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass
        pprint(
            f"Cleaned up Unity TCP connection for {addr} (clients={len(tcp_clients)})"
        )


async def run_servers():
    """Run WebSocket (HTML), raw TCP (Unity), and scoreboard UDP together."""
    global _main_loop
    _main_loop = asyncio.get_running_loop()
    start_score_udp()

    # Bind ports first so a leftover glambot_tcp process fails fast and clearly.
    try:
        tcp_server = await asyncio.start_server(tcp_handler, TCP_HOST, TCP_PORT)
    except OSError as e:
        pprint(
            f"FATAL: TCP port {TCP_PORT} already in use. "
            "Stop the other glambot_tcp.py window/process, then restart."
        )
        pprint(f"  {e}")
        raise SystemExit(1) from e

    try:
        async with websockets.serve(
            websocket_handler,
            WS_HOST,
            WS_PORT,
            ping_interval=30,
            ping_timeout=15,
            close_timeout=10,
            compression=None,
        ), tcp_server:
            pprint(f"WebSocket (HTML) listening on {WS_HOST}:{WS_PORT}")
            pprint("  Connect HTML: ws://127.0.0.1:12345")
            pprint(f"Raw TCP (Unity) listening on {TCP_HOST}:{TCP_PORT}")
            pprint("  Connect Unity Socket: IP=127.0.0.1  Port=5555")
            pprint(
                f"Scoreboard UDP: listen :{SCORE_LISTEN_PORT}, "
                f"Arduino {SCORE_ARDUINO_IP}:{SCORE_ARDUINO_PORT}"
            )
            pprint(f"Commands: {HELP_TEXT}")

            # Robot keeps queued moves even if this process died mid-pattern.
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, robot1_sanitize_on_boot)

            await asyncio.Future()
    except OSError as e:
        pprint(
            f"FATAL: WebSocket port {WS_PORT} already in use. "
            "Stop the other glambot_tcp.py window/process, then restart."
        )
        pprint(f"  {e}")
        raise SystemExit(1) from e


if __name__ == "__main__":
    try:
        asyncio.run(run_servers())
    except KeyboardInterrupt:
        pprint("Server shutting down.")
    except SystemExit:
        raise
