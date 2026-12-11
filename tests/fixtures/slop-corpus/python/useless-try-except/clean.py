import json


def load_config(path):
    with open(path) as f:
        return json.load(f)


def parse_port(value):
    port = int(value)
    if not 0 < port < 65536:
        raise ValueError(f"port out of range: {port}")
    return port
