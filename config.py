# SimpleChat Configuration Module
# Copyright (C) 2024  SimpleChat Contributors
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import os
import sys
import copy

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

DEFAULT_CONFIG = {
    "config": {
        # Enable environment variable overrides for debugging/testing
        # Set to false in production to prevent unintended config changes
        "environ_override": True,
    },
    "simplechat": {
        "api_base_url": "https://openrouter.ai/api/v1",
        "api_model": "openrouter/free",
        "api_key": "[NONE]",
        "request_timeout": 120,
    },
    "logging": {
        "log_dir": "logs",
        "log_file": "chat.log",
        "max_size_mb": 4,
    },
    "server": {
        "host": "0.0.0.0",
        "port": 5000,
    },
}


def load_config(config_path=None):
    if config_path is None:
        config_path = os.environ.get("SIMPLECHAT_CONFIG", "config.toml")

    config = copy.deepcopy(DEFAULT_CONFIG)

    if os.path.exists(config_path):
        with open(config_path, "rb") as f:
            user_config = tomllib.load(f)
            for section, values in user_config.items():
                if section in config:
                    config[section].update(values)
                else:
                    config[section] = values

    environ_override = config.get("config", {}).get("environ_override", True)

    if environ_override:
        for section, values in config.items():
            if section == "config":
                continue
            for key, default_value in values.items():
                env_key = f"{section.upper()}_{key.upper()}"
                env_value = os.environ.get(env_key)
                if env_value is not None:
                    if isinstance(default_value, int):
                        config[section][key] = int(env_value)
                    elif isinstance(default_value, float):
                        config[section][key] = float(env_value)
                    else:
                        config[section][key] = env_value

    return config


CONFIG = load_config()
