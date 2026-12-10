import json


def load_config(path):
    try:
        with open(path) as f:
            config = json.load(f)
    except Exception as e:
        raise e
    return config


def parse_port(value):
    try:
        port = int(value)
    except ValueError:
        raise
    return port
