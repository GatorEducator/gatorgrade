"""Generates a list of commands to be run through gatorgrader."""

from collections import namedtuple
from pathlib import Path
from typing import Any, List, Optional

import yaml

from gatorgrade.input.set_up_shell import run_setup

# represent data for a check from the configuration file.
# every check will have data (i.e., "check") and some may also have a "file_context",
# which is a file path associated with the check to be used when running the check.
CheckData = namedtuple("CheckData", ["file_context", "check"])

# error message raised when cyclic YAML aliases are encountered
CYCLIC_YAML_ERROR = "Cyclic reference detected in YAML configuration."

# define the default encoding
DEFAULT_ENCODING = "utf8"

# define the number of elements in YAML data that includes setup commands
DATA_WITH_SETUP_LENGTH = 2


def parse_yaml_file(file_path: Path) -> List[Any]:
    """Parse a YAML file and return its contents as a list of dictionaries."""
    # confirm that the file exists before attempting to read from it
    if file_path.exists():
        # read the contents of the specified file using the default
        # encoding and then parse that file using the yaml package
        with open(file_path, encoding=DEFAULT_ENCODING) as file:
            # after parsing with the yaml module, return a list
            # of all of the contents specified in the file
            data = yaml.load_all(file, Loader=yaml.FullLoader)
            return list(data)
    # some aspect of the file does not exist
    # (i.e., wrong file or wrong directory)
    # and thus parsing with YAML is not possible;
    # return a blank list that calling function handles
    return []


def reformat_yaml_data(data: List[Any]) -> List[CheckData]:
    """Reformat the raw data from a YAML file into a list of tuples."""
    reformatted_data: List[CheckData] = []
    if len(data) == DATA_WITH_SETUP_LENGTH:
        # removes the setup commands
        setup_commands = data.pop(0)
        run_setup(setup_commands)
    add_checks_to_list(None, data[0], reformatted_data)
    return reformatted_data


def add_checks_to_list(
    path: Optional[str],
    data_list: List[Any],
    reformatted_data: List[CheckData],
    visited: Optional[set[int]] = None,
) -> None:
    """Recursively loop through the data and add checks that are found to the reformatted list."""
    # track active ancestor containers so cyclic YAML aliases fail cleanly
    if visited is None:
        visited = set()
    list_id = id(data_list)
    if list_id in visited:
        raise ValueError(CYCLIC_YAML_ERROR)
    visited.add(list_id)
    # saves the current path to keep track of the location
    current_path = path
    try:
        for ddict in data_list:
            dict_id = id(ddict)
            if dict_id in visited:
                raise ValueError(CYCLIC_YAML_ERROR)
            visited.add(dict_id)
            try:
                for item in ddict:
                    if isinstance(
                        ddict[item], list
                    ):  # checks if the current dictionary has another list as its value
                        if not path:
                            path = item
                        else:
                            path = f"{path}/{item}"
                        # runs this same function on the list inside of a dictionary
                        add_checks_to_list(
                            path, ddict[item], reformatted_data, visited
                        )
                        path = current_path
                    # adds the current check to the reformatted data list
                    else:
                        reformatted_data.append(
                            CheckData(file_context=path, check=ddict)
                        )
                        break
            finally:
                visited.discard(dict_id)
    finally:
        visited.discard(list_id)
